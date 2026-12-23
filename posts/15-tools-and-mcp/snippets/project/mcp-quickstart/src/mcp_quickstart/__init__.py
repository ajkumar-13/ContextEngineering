"""mcp-quickstart: a small MCP server around refund rules that can be tested offline.

The rules live in ``refunds``. ``server`` is the thin wrapper that offers them as a
tool, a resource and a prompt.
"""
from __future__ import annotations

from .refunds import (
    Decision,
    Order,
    REFUND_POLICY,
    check_refund_eligibility,
)

__all__ = ["Decision", "Order", "REFUND_POLICY", "check_refund_eligibility"]
__version__ = "0.1.0"
