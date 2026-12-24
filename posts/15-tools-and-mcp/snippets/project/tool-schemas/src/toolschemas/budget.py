"""What does a tool catalogue cost on every call?

The name, the description and the parameters of every tool are part of the prompt, so they
take window space and are billed on each call. This module estimates both.

The token counts are estimates from the number of characters, so the module needs no
tokeniser. They are good enough to compare two catalogues in English. Many other languages
need more tokens for the same number of characters. For a bill, count with the provider's
own tokeniser.
"""
from __future__ import annotations

import json

# Rough number of characters per token for English JSON. A rule of thumb, not a tokeniser.
_CHARS_PER_TOKEN = 4.0


def estimate_tokens(text: str) -> int:
    """Estimate the number of tokens from the number of characters."""
    return max(1, round(len(text) / _CHARS_PER_TOKEN))


def schema_tokens(tool_schema: dict) -> int:
    """Estimate the tokens one tool definition occupies when serialised into the prompt."""
    # ensure_ascii=False counts "é" as one character, and not as the six of its escape "\u00e9"
    return estimate_tokens(json.dumps(tool_schema, separators=(",", ":"), ensure_ascii=False))


def catalog_tokens(tools: list[dict]) -> int:
    """Total estimated tokens for a whole tool catalogue."""
    return sum(schema_tokens(t) for t in tools)


def catalog_cost_usd(tools: list[dict], input_price_per_mtok: float = 2.0) -> float:
    """Estimated cost in dollars of sending this catalogue once, at a given input price.

    ``input_price_per_mtok`` is in dollars per million input tokens. The default is the price
    of Claude Sonnet 5.6, from Anthropic's "Pricing" page, consulted 23 December 2026.
    """
    return catalog_tokens(tools) * input_price_per_mtok / 1_000_000


def trim(tools: list[dict], keep: int) -> list[dict]:
    """Keep only the first ``keep`` tools, in catalogue order.

    This is a cut and not a selection, because it never looks at the user's message.
    """
    if keep < 0:
        raise ValueError("keep must be non-negative")
    return tools[:keep]
