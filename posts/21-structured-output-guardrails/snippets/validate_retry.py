"""Validate a reply, send the error back, and retry with a cap.

The task: extract four fields from a support ticket. A small validator checks the reply against a part
of JSON Schema (type, enum, required, additionalProperties, minimum, maximum) and against one rule
across two fields that the schema does not state.

There is no model here. A stub answers in its place: its first reply to each input carries a fault that
we wrote down, and on a retry it repairs what the error names, except for one fault that never goes
away. So the counts are invented, and they measure no real model. Look at the last two tables: which
kinds of failure does a retry clear, which stay, and how many calls does that take?
"""
import json
import random

SCHEMA = {
    "type": "object",
    "properties": {
        "order_id": {"type": "string"},
        "category": {"type": "string", "enum": ["refund", "shipping", "account", "other"]},
        "priority": {"type": "integer", "minimum": 1, "maximum": 5},
        "refund_amount": {"type": ["number", "null"]},
    },
    "required": ["order_id", "category", "priority", "refund_amount"],
    "additionalProperties": False,
}
TYPES = {"object": dict, "string": str, "integer": int, "number": (int, float), "null": type(None)}


def schema_errors(record, schema=SCHEMA):
    """Check a record against the part of JSON Schema that this task uses; one message for each fault."""
    if not isinstance(record, dict):
        return ["the reply is not a JSON object"]
    errors = [f"missing required field '{k}'" for k in schema["required"] if k not in record]
    if schema.get("additionalProperties") is False:
        errors += [f"unexpected field '{k}'" for k in record if k not in schema["properties"]]
    for key, rule in schema["properties"].items():
        if key not in record:
            continue
        value, types = record[key], rule["type"] if isinstance(rule["type"], list) else [rule["type"]]
        if isinstance(value, bool) or not isinstance(value, tuple(TYPES[t] for t in types)):
            errors.append(f"'{key}' must be {' or '.join(types)}")
        elif "enum" in rule and value not in rule["enum"]:
            errors.append(f"'{key}' must be one of {', '.join(rule['enum'])}, not '{value}'")
        elif "minimum" in rule and not rule["minimum"] <= value <= rule["maximum"]:
            errors.append(f"'{key}' must be from {rule['minimum']} to {rule['maximum']}, not {value}")
    return errors


def rule_errors(record):
    """The rule across fields: a refund carries an amount, and nothing else does."""
    if (record["category"] == "refund") != isinstance(record["refund_amount"], (int, float)):
        return ["'refund_amount' must be a number for a refund and null otherwise"]
    return []


def check(reply):
    """Parse the reply, check its shape, then the rule. Returns (record or None, list of errors)."""
    try:
        record = json.loads(reply)
    except json.JSONDecodeError as e:
        return None, [f"not valid JSON ({e})"]
    errors = schema_errors(record) or rule_errors(record)
    return (None, errors) if errors else (record, [])


class Refused(Exception):
    """The model declined. That is a decision for the guardrails, and not a parse error."""


class CutOff(Exception):
    """The reply hit max_tokens. New wording does not help; a larger limit does."""


class Unfinished(Exception):
    """The reply ended for any other reason, such as schema_enforcement_failed, so it is not parsed."""


class Exhausted(Exception):
    """Every attempt failed validation. Raise it, so that somebody counts it."""


def parse_with_retry(call, messages, max_attempts=3):
    """Call the model until its reply validates, feeding each error back as the repair instruction."""
    messages = list(messages)
    for attempt in range(1, max_attempts + 1):
        reply, stop = call(messages)
        if stop == "refusal":
            raise Refused(reply)
        if stop == "max_tokens":
            raise CutOff(reply)
        if stop != "end_turn":
            raise Unfinished(stop)
        record, errors = check(reply)
        if not errors:
            return record, attempt
        messages += [
            {"role": "assistant", "content": reply},
            {"role": "user", "content": "That reply did not validate: "
             + "; ".join(errors) + ". Return the corrected JSON object only."},
        ]
    raise Exhausted(errors)


# ---- the stub: first replies with a fault, repairs on request -----------------------------------

GOOD = {"order_id": "A-1043", "category": "refund", "priority": 4, "refund_amount": 59.0}
FAULTS = {  # fault -> (first reply, stop reason)
    "preamble": ("Sure, here is the JSON: " + json.dumps(GOOD), "end_turn"),
    "code fence": ("```json\n" + json.dumps(GOOD) + "\n```", "end_turn"),
    "trailing comma": (json.dumps(GOOD)[:-1] + ",}", "end_turn"),
    "extra field": (json.dumps({**GOOD, "note": "customer is upset"}), "end_turn"),
    "enum case": (json.dumps({**GOOD, "category": "Refund"}), "end_turn"),
    "out of range": (json.dumps({**GOOD, "priority": 7}), "end_turn"),
    "cross-field": (json.dumps({**GOOD, "refund_amount": None}), "end_turn"),
    "two faults": (json.dumps({**GOOD, "category": "Refund", "note": "x"}), "end_turn"),
    "persistent": (json.dumps({**GOOD, "refund_amount": None}), "end_turn"),
    "cut off": (json.dumps(GOOD)[:40], "max_tokens"),
    "refusal": ("I can't help with that request.", "refusal"),
}
SECOND = {  # the second reply: "two faults" has mended one of them, "persistent" none
    "two faults": json.dumps({**GOOD, "category": "Refund"}),
    "persistent": json.dumps({**GOOD, "refund_amount": None}),
}


def stub(fault, log):
    """Stand in for a model whose first reply carries `fault`. Each call adds a line to `log`."""
    def call(messages):
        log.append(fault)
        repairs = sum(1 for m in messages if m["content"].startswith("That reply did not validate"))
        if fault is None:
            return json.dumps(GOOD), "end_turn"
        if repairs == 0:
            return FAULTS[fault]
        if fault == "persistent" or (fault == "two faults" and repairs == 1):
            return SECOND[fault], "end_turn"
        return json.dumps(GOOD), "end_turn"
    return call


def first_reply_class(fault):
    """Sort the first reply into a column of the table, before any retry."""
    if fault is None:
        return "valid"
    reply, stop = FAULTS[fault]
    if stop != "end_turn":
        return {"max_tokens": "cut off", "refusal": "refused"}[stop]
    try:
        record = json.loads(reply)
    except json.JSONDecodeError:
        return "not JSON"
    return "schema" if schema_errors(record) else "rule"


# Invented fault counts per 100 inputs. With a prompt instruction, every kind of fault occurs. A schema
# without strict mode is followed as well as the model can. A strict schema leaves a refusal, a cut-off
# at max_tokens, a label with other capitals (documented for Claude Haiku 5.5), the range of the
# priority (Anthropic's API does not support minimum and maximum), and the rule across fields.
LAB = {
    "prompt instruction": {"preamble": 6, "code fence": 8, "trailing comma": 3, "extra field": 4,
                           "enum case": 3, "out of range": 2, "cross-field": 3, "two faults": 2,
                           "persistent": 1, "cut off": 1, "refusal": 1},
    "schema, not strict": {"trailing comma": 1, "extra field": 2, "enum case": 2, "out of range": 2, "cross-field": 3,
                           "two faults": 1, "persistent": 1, "cut off": 1, "refusal": 1},
    "strict (constrained)": {"enum case": 1, "out of range": 2, "cross-field": 3, "persistent": 1,
                             "cut off": 1, "refusal": 1},
}
FIRST = ["valid", "not JSON", "schema", "rule", "cut off", "refused"]
AFTER = ["valid", "cut off", "refused", "exhausted"]


def run_lab(counts, n=100, seed=21):
    """Send n inputs through the capped loop. Returns the first replies by kind, the outcomes and the calls."""
    faults = [f for f, k in counts.items() for _ in range(k)]
    faults += [None] * (n - len(faults))
    random.Random(seed).shuffle(faults)
    first, after, log = dict.fromkeys(FIRST, 0), dict.fromkeys(AFTER, 0), []
    ask = [{"role": "user", "content": "Ticket: order A-1043 arrived broken, refund the 59 dollars."}]
    for fault in faults:
        first[first_reply_class(fault)] += 1
        try:
            parse_with_retry(stub(fault, log), ask)
            after["valid"] += 1
        except CutOff:
            after["cut off"] += 1
        except Refused:
            after["refused"] += 1
        except Exhausted:
            after["exhausted"] += 1
    return first, after, len(log)


if __name__ == "__main__":
    ask = [{"role": "user", "content": "Ticket: order A-1043 arrived broken, refund the 59 dollars."}]
    print("one input whose first reply has two faults, capped at 3 attempts:")
    record, attempts = parse_with_retry(stub("two faults", []), ask)
    for reply in (FAULTS["two faults"][0], SECOND["two faults"]):
        print("  rejected: " + "; ".join(check(reply)[1]))
    print(f"  valid on attempt {attempts}: {json.dumps(record)}")

    results = {m: run_lab(c) for m, c in LAB.items()}
    print("\n100 inputs per mechanism, stub model, illustrative fault counts")
    print("first reply           " + "".join(f"{h:>10}" for h in FIRST))
    for m, (first, _, _) in results.items():
        print(f"{m:<22}" + "".join(f"{first[h]:>10}" for h in FIRST))
    print("after the capped loop " + "".join(f"{h:>10}" for h in AFTER) + f"{'calls':>10}")
    for m, (_, after, calls) in results.items():
        print(f"{m:<22}" + "".join(f"{after[h]:>10}" for h in AFTER) + f"{calls:>10}")
