"""Offline tests for tool-schemas. stdlib + pytest only; no network, no key."""
from __future__ import annotations

import pytest

from toolschemas import (
    catalog_cost_usd,
    catalog_tokens,
    estimate_tokens,
    is_valid,
    schema_tokens,
    trim,
    validate,
)

WEATHER = {
    "name": "get_weather",
    "description": "Get the current weather for a city.",
    "input_schema": {
        "type": "object",
        "properties": {
            "city": {"type": "string", "description": "City name"},
            "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]},
        },
        "required": ["city"],
        "additionalProperties": False,
    },
}
REFUND = {
    "name": "issue_refund",
    "description": "Issue a refund for an order.",
    "input_schema": {
        "type": "object",
        "properties": {"order_id": {"type": "string"}, "amount": {"type": "number"}},
        "required": ["order_id", "amount"],
        "additionalProperties": False,
    },
}


def test_estimate_tokens_counts_four_characters_per_token():
    assert estimate_tokens("a" * 40) == 10
    assert estimate_tokens("") >= 1


def test_catalog_tokens_monotonic_in_catalogue_size():
    full = catalog_tokens([WEATHER, REFUND])
    trimmed = catalog_tokens(trim([WEATHER, REFUND], keep=1))
    assert trimmed < full  # fewer tools -> fewer tokens
    assert full == schema_tokens(WEATHER) + schema_tokens(REFUND)


def test_schema_tokens_count_characters_and_not_their_escapes():
    assert schema_tokens({"description": "é" * 40}) == schema_tokens({"description": "e" * 40})


def test_schema_tokens_count_json_without_spaces():
    assert schema_tokens({"a": 1, "b": 2, "c": 3, "d": 4}) == 6  # 25 characters


def test_cost_is_tokens_times_price():
    assert catalog_cost_usd([WEATHER]) == pytest.approx(catalog_tokens([WEATHER]) * 2.0 / 1_000_000)
    assert catalog_cost_usd([WEATHER], 3.0) == pytest.approx(catalog_tokens([WEATHER]) * 3.0 / 1_000_000)


def test_trim_keeps_the_first_tools():
    assert trim([WEATHER, REFUND], keep=1) == [WEATHER]
    with pytest.raises(ValueError):
        trim([WEATHER, REFUND], keep=-1)


def test_validate_accepts_a_good_payload():
    payload = {"city": "Paris", "unit": "celsius"}
    assert is_valid(payload, WEATHER["input_schema"])
    assert validate(payload, WEATHER["input_schema"]) == []


def test_validate_rejects_missing_required():
    errs = validate({"unit": "celsius"}, WEATHER["input_schema"])
    assert any("missing required property 'city'" in e for e in errs)


def test_validate_rejects_wrong_type():
    errs = validate({"order_id": "x", "amount": "free"}, REFUND["input_schema"])
    assert any("expected number" in e for e in errs)


def test_validate_rejects_additional_property():
    errs = validate({"city": "Paris", "nope": 1}, WEATHER["input_schema"])
    assert any("additional property 'nope'" in e for e in errs)


def test_validate_rejects_bad_enum():
    errs = validate({"city": "Paris", "unit": "kelvin"}, WEATHER["input_schema"])
    assert any("not in enum" in e for e in errs)


def test_validate_rejects_bool_as_number():
    # bool must not satisfy integer/number, matching JSON Schema semantics
    errs = validate({"order_id": "x", "amount": True}, REFUND["input_schema"])
    assert any("expected number" in e for e in errs)
    assert not is_valid(True, {"type": "integer"}) and is_valid(True, {"type": "boolean"})
    assert not is_valid(True, {"enum": [0, 1]})
    assert not is_valid([True], {"enum": [[1]]}) and not is_valid({"a": 1}, {"enum": [{"a": True}]})
    assert not is_valid([1], {"enum": [[1, 2]]}) and not is_valid({"a": 1}, {"enum": [{"a": 1, "b": 2}]})
    assert is_valid([1.0, {"a": True}], {"enum": [[1, {"a": True}]]})  # 1 and 1.0 are the same JSON number


def test_validate_reads_numbers_as_json_does():
    assert is_valid(2, {"type": "number"}) and is_valid(2.5, {"type": "number"})
    assert is_valid(2.0, {"type": "integer"}) and not is_valid(2.5, {"type": "integer"})
    assert not is_valid(2.5, {"type": "string"})
    # json.loads accepts NaN and Infinity, and JSON does not.
    assert validate(float("nan"), {"type": "number"}) == ["$: expected number, got nan"]
    assert validate(float("inf"), {"type": "number"}) == ["$: expected number, got inf"]


def test_validate_accepts_a_list_of_types():
    note = {"type": ["string", "null"]}
    assert is_valid("gift", note) and is_valid(None, note)
    assert validate(3, note) == ["$: expected string or null, got int"]


def test_validate_checks_nested_values():
    schema = {"type": "object", "properties": {"ids": {"type": "array", "items": {"type": "string"}}}}
    assert validate({"ids": ["a", 2]}, schema) == ["$.ids[1]: expected string, got int"]
    assert validate(["a"], {"items": {"type": "integer"}}) == ["$[0]: expected integer, got str"]  # also without a type
    assert validate({}, {"required": ["id"]}) == ["$: missing required property 'id'"]  # also without a type
    assert is_valid({"extra": 1}, {"type": "object"})  # extra properties pass unless the schema forbids them


@pytest.mark.parametrize("rule", [{"minimum": 0}, {"anyOf": [{"type": "integer"}]}, {"type": "int"},
                                  {"additionalProperties": {"type": "string"}}, True, False, [{"type": "string"}]])
def test_validate_refuses_a_rule_it_does_not_know(rule):
    # The property is absent from the instance, and the schema is refused all the same.
    for schema in ({"properties": {"n": rule}}, {"items": rule}):
        with pytest.raises(ValueError, match="not supported"):
            validate({}, schema)


def test_validate_allows_notes_in_a_schema():
    schema = {"type": "string", "title": "Start", "description": "With its zone.", "format": "date-time",
              "readOnly": True, "default": "", "examples": ["2026-09-01T06:00:00Z"]}
    assert is_valid("2026-09-01T06:00:00Z", schema)
