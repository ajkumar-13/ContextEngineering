"""The model call, in one place. Another provider means changes in this file only."""
from __future__ import annotations

import json

from anthropic import Anthropic

_client: Anthropic | None = None


class NoAnswer(RuntimeError):
    """The model did not finish its reply. The message is the stop reason, such as refusal or max_tokens."""


def _claude() -> Anthropic:
    """Build the client on first use, so importing this module needs no API key."""
    global _client
    if _client is None:
        _client = Anthropic()
    return _client


def chat(system: str, user: str, *, model: str, schema: dict, max_tokens: int, effort: str = "medium") -> dict:
    """One call that returns a JSON object in the shape of the schema.

    max_tokens has to hold the model's thinking as well as the answer. Our two default models take no
    temperature, so two runs can differ in wording.
    """
    resp = _claude().messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    )
    # The schema holds for a finished reply only, so look at the stop reason before parsing.
    if resp.stop_reason != "end_turn":
        raise NoAnswer(resp.stop_reason)
    return json.loads("".join(block.text for block in resp.content if block.type == "text"))
