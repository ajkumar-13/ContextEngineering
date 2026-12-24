"""Does a JSON object match the schema of a tool?

This small validator covers the part of JSON Schema that a tool call uses: ``type`` (one name
or a list), ``required``, ``properties``, ``enum``, ``additionalProperties`` (true or false)
and array ``items``. It returns a list of readable errors, which can go back to the model in
a retry. An empty list means that the object is valid.

A schema that uses any other rule, such as ``minimum``, raises a ValueError. If the rule were
skipped, a value that breaks it would look valid. Notes for the reader, such as
``description``, are allowed. ``format`` counts as one, as JSON Schema does by default.

In production, use the ``jsonschema`` library or a Pydantic model.
"""
from __future__ import annotations

import math

_RULES = {"type", "required", "properties", "enum", "additionalProperties", "items"}
_NOTES = {"title", "description", "default", "examples", "format", "deprecated", "readOnly", "writeOnly",
          "$schema", "$id", "$comment"}
_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "null": type(None),
}


def _type_ok(value, type_name: str) -> bool:
    if isinstance(value, bool):  # a subclass of int in Python, and a type of its own in JSON
        return type_name == "boolean"
    if isinstance(value, float):  # JSON has no NaN and no infinity, and counts 2.0 as an integer
        return math.isfinite(value) and (type_name == "number" or type_name == "integer" and value.is_integer())
    return isinstance(value, _TYPES[type_name])


def _same(a, b) -> bool:
    """Compare two values as JSON does. In Python True == 1, also inside lists and objects."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return isinstance(a, bool) == isinstance(b, bool) and a == b


def _type_names(schema: dict) -> list[str]:
    t = schema.get("type", [])
    return [t] if isinstance(t, str) else t


def _check_schema(schema: dict, path: str) -> None:
    """Raise ValueError if the schema, or a schema inside it, holds a rule that this module does not know."""
    if not isinstance(schema, dict):
        raise ValueError(f"{path}: not supported: a schema that is not an object")
    unknown = [f"keyword '{k}'" for k in schema if k not in _RULES | _NOTES]
    unknown += [f"type '{t}'" for t in _type_names(schema) if t not in _TYPES]
    if not isinstance(schema.get("additionalProperties", True), bool):
        unknown.append("a schema in 'additionalProperties'")
    if unknown:
        raise ValueError(f"{path}: not supported: {', '.join(unknown)}")
    for key, sub in schema.get("properties", {}).items():
        _check_schema(sub, f"{path}.{key}")
    if "items" in schema:
        _check_schema(schema["items"], f"{path}[]")


def validate(instance, schema: dict) -> list[str]:
    """Return a list of validation error strings; an empty list means the instance is valid.

    Raises ValueError if the schema holds a rule that this module does not know.
    """
    _check_schema(schema, "$")  # first, so that the error does not depend on the instance
    return _errors(instance, schema, "$")


def _errors(instance, schema: dict, path: str) -> list[str]:
    errors: list[str] = []
    types = _type_names(schema)
    if types and not any(_type_ok(instance, t) for t in types):
        got = instance if isinstance(instance, float) else type(instance).__name__  # "got nan" says more than "got float"
        errors.append(f"{path}: expected {' or '.join(types)}, got {got}")
        return errors  # with the wrong type, further errors would only confuse

    if "enum" in schema and not any(_same(instance, v) for v in schema["enum"]):
        errors.append(f"{path}: {instance!r} not in enum {schema['enum']}")

    if isinstance(instance, dict):
        for req in schema.get("required", []):
            if req not in instance:
                errors.append(f"{path}: missing required property '{req}'")
        props = schema.get("properties", {})
        for key, val in instance.items():
            if key in props:
                errors += _errors(val, props[key], f"{path}.{key}")
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: additional property '{key}' is not allowed")

    if isinstance(instance, list) and "items" in schema:
        for i, item in enumerate(instance):
            errors += _errors(item, schema["items"], f"{path}[{i}]")

    return errors


def is_valid(instance, schema: dict) -> bool:
    return not validate(instance, schema)
