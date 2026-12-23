"""Post 17, section 8: the total cost of a session about one document, cached against retrieved.

Run from the series root:  uv run python posts/17-advanced-retrieval/diagrams/src/04-session-cost.py
Writes posts/17-advanced-retrieval/diagrams/04-session-cost.svg.

Every plotted value is computed by session_cost in route_costs.py (imported): five fresh 400-token chunks per
question against a 25,000-token contract that is written to the cache once and then read. The uncached
contract is left out, because it would reach 3 dollars. The values that the post names are asserted.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
POST = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(POST / "snippets"))
from figkit import Figure, Box  # noqa: E402
import route_costs as rc  # noqa: E402

XS = [1, 10, 20, 30, 40, 50, 60]
CHUNKS = [rc.session_cost(n)[0] for n in XS]
CACHED = [rc.session_cost(n)[2] for n in XS]
at = dict(zip(XS, zip(CHUNKS, CACHED)))
assert [f"{v:.4f}" for v in at[1]] == ["0.0040", "0.0625"]
assert [f"{v:.3f}" for v in at[10]] == ["0.040", "0.085"]
assert [f"{v:.2f}" for v in at[40]] == ["0.16", "0.16"] and [f"{v:.2f}" for v in at[60]] == ["0.24", "0.21"]
assert f"{rc.session_cost(60)[1]:.2f}" == "3.00"
# the lines meet at question 40: chunks are cheaper before it, the contract after it
assert rc.session_cost(39)[0] < rc.session_cost(39)[2] and rc.session_cost(41)[0] > rc.session_cost(41)[2]

BODY = (POST / "index.md").read_text(encoding="utf-8")
for phrase in ("the totals meet at question 40, at 0.16 dollars each", "from the 41st on the contract is cheaper",
               "After ten questions it has cost 0.085 dollars, against 0.040."):
    assert phrase in BODY, phrase

fig = Figure(
    "04-session-cost", "Cached, the contract catches up only at question 40",
    "A line chart of the total cost of a session about one 25,000-token contract on Claude Sonnet 5.6, over 1 to 60 "
    "questions. Five fresh chunks per question start at $0.004 and rise in a straight line to $0.24. The cached "
    "contract starts at $0.0625, because the first call writes the cache, then rises more slowly to $0.21. The lines "
    "meet at question 40, at $0.16.",
    subtitle="Total cost of retrieved material on Claude Sonnet 5.6, one contract of 25,000 tokens.", data_w=True)
body = Box(40, 104, 880, 360)
fig.line_chart(
    body,
    [dict(xs=XS, ys=CHUNKS, color="ink", label="five fresh chunks", shape="circle"),
     dict(xs=XS, ys=CACHED, color="stable", label="cached contract", shape="square")],
    x=(1, 60, XS), y=(0, 0.25, [0, 0.05, 0.10, 0.15, 0.20, 0.25]),
    x_label="questions in the session, never more than five minutes apart", y_label="dollars, total",
    fmt_y=lambda v: f"${v:.2f}", label_w=184)
fig.caption("The first call pays 0.0625 dollars for the cache write, and each later question saves only 0.0015.")
fig.write()
