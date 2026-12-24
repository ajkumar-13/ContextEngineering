"""Triager sub-agent: sorts a thread into one of four buckets. Cheap model, no tools, no memory."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .llm import NoAnswer, chat

VALID_BUCKETS = {"reply_needed", "info_only", "promotional", "automated_no_reply"}
SYSTEM = (Path(__file__).resolve().parents[2] / "prompts" / "triager_system.md").read_text(encoding="utf-8")
SCHEMA = {
    "type": "object",
    "properties": {
        "bucket": {"type": "string", "enum": sorted(VALID_BUCKETS)},
        "reason": {"type": "string"},
        "confidence": {"type": "number"},
    },
    "required": ["bucket", "reason", "confidence"],
    "additionalProperties": False,
}


def triage(thread: list[dict]) -> dict:
    rendered = "\n\n".join(f"From: {m['from']}\nSubject: {m.get('subject','')}\n\n{m['body']}" for m in thread)
    try:
        out = chat(
            SYSTEM,
            f"Thread:\n\n{rendered}",
            model=os.environ.get("EMAILBOT_TRIAGE_MODEL", "claude-haiku-5-5"),
            schema=SCHEMA,
            max_tokens=1024,
            effort="low",
        )
    except (NoAnswer, json.JSONDecodeError) as e:
        return {"bucket": "reply_needed", "reason": f"triager failed: {e}", "confidence": 0.0, "failed": True}
    bucket = out["bucket"].lower()   # this model may change the capitals of an enum value
    if bucket not in VALID_BUCKETS:
        bucket = "reply_needed"
    return {"bucket": bucket, "reason": out["reason"], "confidence": out["confidence"]}
