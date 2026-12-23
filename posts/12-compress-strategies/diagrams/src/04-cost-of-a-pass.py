"""Post 12, section 9: how many later calls a compression pass needs to pay for the cache that it breaks.

Run from anywhere:  python posts/12-compress-strategies/diagrams/src/04-cost-of-a-pass.py
Writes posts/12-compress-strategies/diagrams/04-cost-of-a-pass.svg.
The history sizes come from compaction_policy.py (the trace of the two-trigger run at turns 25 and 98). The prices are
those of Claude Sonnet 5.6 on Anthropic's pricing page, consulted 23 December 2026: 2 dollars per million input tokens,
10 per million output tokens, a five-minute cache write at 1.25 and a cache read at 0.05 times the input price.
Assumptions, as in the post: layers 01 and 02 and the history are cached, layers 03 and 04 are sent last; after a pass
the whole history is written again; the summary call reads the cached prefix and history and writes 3,000 tokens.
Its short instruction and its thinking are left out. The numbers that the post states are asserted.
"""
import runpy
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Figure, Box  # noqa: E402

POST = Path(__file__).resolve().parents[2]
M = runpy.run_path(str(POST / "snippets" / "compaction_policy.py"), run_name="snippet")
trace = []
M["run"]("two-trigger", trace)
HIST = {t: (sum(before[2:]), sum(after[2:])) for t, before, after in trace}
assert HIST[25] == (139_000, 98_000) and HIST[98] == (162_840, 23_700)

INPUT, OUTPUT = 2 / 1e6, 10 / 1e6
WRITE, READ = 1.25 * INPUT, 0.05 * INPUT


def behind(turn, call_cost=0.0):
    """Extra dollars directly after the pass, dollars saved by each later call, and the call that breaks even."""
    old, new = HIST[turn]
    extra = call_cost + new * WRITE - old * READ
    saving = (old - new) * READ
    return extra, saving, extra / saving


SOFT = behind(25)
HARD = behind(98, (M["PREFIX"] + HIST[98][0]) * READ + M["SUMMARY"] * OUTPUT)
assert [f"{v:.4f}" for v in SOFT[:2]] == ["0.2311", "0.0041"] and 56 < SOFT[2] < 57
assert f"{HARD[0]:.4f}" == "0.0897" and 6 < HARD[2] < 7
FRESH = behind(98, HIST[98][0] * INPUT + M["SUMMARY"] * OUTPUT)  # the history sent again as uncached text
assert round(FRESH[2]) == 29
SESSION = [M["session_cost"](p, reuse=u) for p, u in (("none", True), ("summarise-only", True), ("two-trigger", True), ("two-trigger", False))]
assert [round(v) for v in SESSION] == [23, 11, 13, 19]
BODY = (POST / "index.md").read_text(encoding="utf-8")
for phrase in ("each later call saves 0.0041", "about 56 more calls", "it pays for itself within seven calls",
               "it needs about 29", "about 23 dollars without compression, 11 with summaries alone, and 13 to 19 with two"):
    assert phrase in BODY, phrase

LAST = 70
soft_x, hard_x = [0, LAST], [0, 13]       # straight lines; the summary's leaves the plot below, so it stops there
line = lambda p, xs: [p[0] - p[1] * x for x in xs]  # noqa: E731
soft_y, hard_y = line(SOFT, soft_x), line(HARD, hard_x)
assert hard_y[-1] > -0.10

desc = ("A line chart of the extra cost in dollars since a compression pass, against the number of calls after it, on "
        "Claude Sonnet 5.6 with a warm cache. The soft pass of turn 25 starts 0.231 dollars behind, because 98,000 "
        "tokens of history are written to the cache again, and falls by 0.0041 a call, so it reaches zero after about "
        "56 calls. The summary of turn 98 starts 0.090 dollars behind, its own call included, and falls by 0.0139 a "
        "call, so it reaches zero before the seventh call.")

fig = Figure("04-cost-of-a-pass", "A pass starts in debt, because it breaks the cache", desc,
             subtitle="Two passes of the simulation, on Claude Sonnet 5.6 with a warm cache; prices of 23 December 2026.",
             data_w=True)
ax = fig.line_chart(
    Box(40, 104, 880, 360),
    [dict(xs=soft_x, ys=soft_y, color="ink", label="soft pass, turn 25", points=False),
     dict(xs=hard_x, ys=hard_y, color="history", label=None, points=False)],
    x=(0, LAST, [0, 10, 20, 30, 40, 50, 60, 70]), y=(-0.10, 0.25, [-0.10, 0, 0.10, 0.20]),
    x_label="calls after the pass", y_label="extra cost so far, dollars",
    fmt_y=lambda v: "0" if abs(v) < 1e-9 else f"{v:.2f}".replace("-", "\u2212"), label_w=168,
    ref_lines=[dict(y=0, label="paid back", at="right")])
ax.text(14, -0.075, "summary, turn 98", style="label", color="history-ink", dy=5)
ax.text(2, 0.235, "0.231 behind", style="label", color="ink", dy=5)
fig.caption("Taken alone, the soft pass needs about 56 calls to pay for itself, the summary fewer than seven.")
fig.write()
