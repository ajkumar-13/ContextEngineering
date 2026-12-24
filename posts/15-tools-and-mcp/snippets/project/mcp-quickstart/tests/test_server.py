"""One test through the MCP server itself. It is skipped where the SDK, ``mcp``, is not installed."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import mcp  # noqa: E402


def test_the_tool_takes_whole_numbers_and_refuses_a_boolean():
    result = asyncio.run(mcp.call_tool("check_refund", {"order_id": "A-4821", "amount_usd": 50}))
    assert "Eligible for automatic refund" in str(result)
    with pytest.raises(Exception, match="amount_usd"):  # without StrictFloat, true would become 1.0
        asyncio.run(mcp.call_tool("check_refund", {"order_id": "A-4821", "amount_usd": True}))
