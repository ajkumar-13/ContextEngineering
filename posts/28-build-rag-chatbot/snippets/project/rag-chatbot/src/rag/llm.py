"""The two model calls of the build. Another provider for them means changes in this file only."""
from __future__ import annotations

import os

from anthropic import Anthropic

_client: Anthropic | None = None


def _claude() -> Anthropic:
    """Build the client on first use, so importing this module needs no API key."""
    global _client
    if _client is None:
        _client = Anthropic()
    return _client


def _text(resp) -> str:
    """The text of a finished reply. A refusal or a reply cut off at max_tokens is an error, not an answer."""
    if resp.stop_reason != "end_turn":
        raise RuntimeError(f"the model did not finish its reply: {resp.stop_reason}")
    return "".join(block.text for block in resp.content if block.type == "text")


def small_llm(prompt: str, *, model: str | None = None) -> str:
    """The cheap call: one short text. Used for the chunk headers."""
    resp = _claude().messages.create(
        model=model or os.environ.get("RAG_HEADER_MODEL", "claude-haiku-5-5"),
        max_tokens=1024,                    # a header is tiny, but thinking counts towards this limit
        output_config={"effort": "low"},    # so ask for little thinking
        messages=[{"role": "user", "content": prompt}],
    )
    return _text(resp)


def chat_llm(messages: list[dict], *, model: str | None = None) -> dict:
    """The main call. Returns the answer and the token usage."""
    # Anthropic's API takes the system prompt as a parameter of its own, not as a message.
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    resp = _claude().messages.create(
        model=model or os.environ.get("RAG_GENERATION_MODEL", "claude-sonnet-5-6"),
        max_tokens=4096,
        system=system,
        messages=[m for m in messages if m["role"] != "system"],
    )
    return {"text": _text(resp), "usage": resp.usage.model_dump()}
