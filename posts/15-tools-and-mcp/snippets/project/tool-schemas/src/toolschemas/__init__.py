"""tool-schemas: cost and correctness for tool definitions.

Two small modules that need no network:

    budget   : estimates what a tool catalogue costs in tokens and dollars per call.
    validate : checks a JSON object against the part of JSON Schema that tools use,
               and returns a list of errors to send back to the model.
"""
from __future__ import annotations

from .budget import (
    catalog_cost_usd,
    catalog_tokens,
    estimate_tokens,
    schema_tokens,
    trim,
)
from .validate import is_valid, validate

__all__ = [
    "catalog_cost_usd",
    "catalog_tokens",
    "estimate_tokens",
    "is_valid",
    "schema_tokens",
    "trim",
    "validate",
]

__version__ = "0.1.0"
