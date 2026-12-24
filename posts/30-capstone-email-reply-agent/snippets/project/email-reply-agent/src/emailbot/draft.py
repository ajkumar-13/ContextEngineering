"""Drafter: puts memory, prior replies and the thread into one request, and returns a draft for review."""
from __future__ import annotations

import json
import os
from email.utils import parseaddr
from pathlib import Path

from .llm import NoAnswer, chat
from .memory import recall_recipient
from .replies import pack_prior_replies, retrieve_prior_replies

SYSTEM = (
    (Path(__file__).resolve().parents[2] / "prompts" / "drafter_system.md")
    .read_text(encoding="utf-8")
    .replace("{{USER_NAME}}", os.environ.get("EMAILBOT_USER_NAME", "Tove Lind"))
    .replace("{{SIGN_OFF}}", os.environ.get("EMAILBOT_USER_SIGNOFF", "Best wishes, Tove"))
)
SCHEMA = {
    "type": "object",
    "properties": {
        "draft": {"type": ["string", "null"]},   # null: this email needs no reply
        "reason": {"type": "string"},
        "needs_attention": {"type": "boolean"},
        "suggested_label": {"type": "string"},
    },
    "required": ["draft", "reason", "needs_attention", "suggested_label"],
    "additionalProperties": False,
}


def _render_thread(thread: list[dict]) -> str:
    return "\n\n".join(
        f"--- message {i+1} ---\nFrom: {m['from']}\nSubject: {m.get('subject','')}\n\n{m['body']}"
        for i, m in enumerate(thread)
    )


def draft(thread: list[dict]) -> dict:
    # memory and search know the bare address, and an email may say "Ines <ines@riverhall.example>"
    sender = parseaddr(thread[-1]["from"])[1] or thread[-1]["from"]
    last_msg = thread[-1]["body"]
    memory_block = recall_recipient(sender)
    prior = retrieve_prior_replies(last_msg, recipient=sender, k=5)
    prior_block = pack_prior_replies(prior)
    thread_block = _render_thread(thread)
    user = (
        f"{memory_block}\n{prior_block}\n[current thread]\n{thread_block}\n\n"
        f"Draft a reply for review."
    )
    try:
        return chat(
            SYSTEM,
            user,
            model=os.environ.get("EMAILBOT_DRAFT_MODEL", "claude-sonnet-5-6"),
            schema=SCHEMA,
            max_tokens=4096,
        )
    except (NoAnswer, json.JSONDecodeError) as e:
        return {"draft": None, "reason": f"drafter failed: {e}", "needs_attention": True, "suggested_label": ""}
