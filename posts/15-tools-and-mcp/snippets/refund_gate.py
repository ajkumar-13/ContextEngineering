"""What does a refund limit do when it stands in the tool's code and not in the prompt?

The script sends four refund requests to the rules behind the check_refund tool. One is allowed, one needs
a manager, and two are refused, whatever the model or the user says.

In the output, look at the third request: the amount is right, and the order is too old. Each request is
judged on its own, and nothing records what was already paid back.

The orders are invented. No model is called, and the MCP server is not started.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "project" / "mcp-quickstart" / "src"))
from mcp_quickstart.refunds import Order, check_refund_eligibility  # noqa: E402

REQUESTS = [  # (order, amount the model asks to refund)
    (Order("A-4821", total_usd=120.0, days_since_purchase=6), 120.0),
    (Order("B-1177", total_usd=2400.0, days_since_purchase=3), 1500.0),
    (Order("C-0932", total_usd=80.0, days_since_purchase=41), 80.0),
    (Order("D-5510", total_usd=60.0, days_since_purchase=2), 95.0),
]

if __name__ == "__main__":
    for order, amount in REQUESTS:
        d = check_refund_eligibility(order, amount)
        flags = f"eligible={d.eligible}, manager={d.requires_manager_approval}"
        print(f"{order.order_id}  {amount:8.2f}  {flags:30s} {d.reason}")
