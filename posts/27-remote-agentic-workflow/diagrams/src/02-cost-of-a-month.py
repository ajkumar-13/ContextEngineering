"""Post 27, section 6: one month of remote agent work, the server bills against the model bill.

Run from the series root:  uv run python posts/27-remote-agentic-workflow/diagrams/src/02-cost-of-a-month.py
Writes posts/27-remote-agentic-workflow/diagrams/02-cost-of-a-month.svg.

Where every number comes from: remote_costs.py, imported, its values asserted against what it prints
and what section 6 quotes. Server bars are cited hourly rates times hours (AWS "Amazon EC2 On-Demand Pricing", US
East (N. Virginia), Linux, consulted 24 December 2026): solid outlines. The model bars rest on illustrative task
sizes on cited Claude Opus 5.6 prices (post 05): dashed outline, and the legend says so.
"""
import runpy
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Figure, Box  # noqa: E402

POST = Path(__file__).resolve().parents[2]
M = runpy.run_path(str(POST / "snippets" / "remote_costs.py"), run_name="snippet")
BODY = (POST / "index.md").read_text(encoding="utf-8")

H = M["MONTH_H"]
xl, big = M["EC2"]["c6i.xlarge"][2], M["EC2"]["c6i.4xlarge"][2]
assert (xl, big, M["WORK_H"], round(H)) == (0.17, 0.68, 176, 730)
r, w, o = M["task_cost"](cache=True)
model, few = M["TASKS"] * (r + w + o), M["FEW_TASKS"] * (r + w + o)
ROWS = [  # label, dollars a month, cited (solid) or illustrative (dashed)
    ("c6i.4xlarge, all month", big * H, True),
    ("Model, 88 tasks", model, False),
    ("c6i.xlarge, all month", xl * H, True),
    ("Model, 10 tasks", few, False),
    ("c6i.xlarge, working hours", xl * M["WORK_H"], True),
]
assert [f"{v:.2f}" for _, v, _ in ROWS] == ["496.40", "304.13", "124.10", "34.56", "29.92"]
assert (M["TASKS"], M["FEW_TASKS"]) == (88, 10)
for phrase in ("496.40", "304.13", "124.10", "34.56", "29.92", "88 tasks cost 304.13 dollars", "Ten tasks cost 34.56 dollars"):
    assert phrase in BODY, phrase

desc = ("Five horizontal bars of dollars per month on one axis from 0 to 500. Solid, from cited rates: a "
        "c6i.4xlarge left running all month, 496.40; a c6i.xlarge all month, 124.10; a "
        "c6i.xlarge stopped outside 176 working hours, 29.92. Dashed, from illustrative task sizes on Claude "
        "Opus 5.6 with caching: the model bill for 88 thirty-minute tasks, 304.13, and for 10, 34.56.")
fig = Figure("02-cost-of-a-month", "Either bill can be the larger one", desc,
             subtitle="Dollars a month at rates of 24 December 2026: EC2 in US East, and Claude Opus 5.6 with a cache.",
             data_w=True)

X0, X1, HI = 256, 840, 500
SCALE = (X1 - X0) / HI
Y0, STEP, BAR_H = 160, 52, 32
fig.legend(40, 128, [dict(color="ink", label="cited rate times hours", mark="outline"),
                     dict(color="ink", label="illustrative task sizes", mark="dashed-outline", dash="proj")],
           direction="row")

AXIS_Y = Y0 + len(ROWS) * STEP - 8
for t in range(0, HI + 1, 100):
    x = X0 + t * SCALE
    if t:
        fig.edge((x, Y0 - 8), (x, AXIS_Y), color="grid", width=0.75)
    fig.text(x, AXIS_Y + 20, f"{t}", "tick", anchor="middle")
fig.edge((X0, Y0 - 8), (X0, AXIS_Y), color="rule")
fig.edge((X0, AXIS_Y), (X1, AXIS_Y), color="rule")
fig.text((X0 + X1) // 2, AXIS_Y + 44, "dollars a month", "note", anchor="middle")

for k, (label, v, cited) in enumerate(ROWS):
    y = Y0 + k * STEP
    fig.text(40, y + 21, label, "label")
    with fig.data():
        bar = Box(X0, y, v * SCALE, BAR_H)
        fig.fill(bar, "neutral-soft", fit=False)
        fig.outline(bar, "ink", width=1.5, dash=None if cited else "proj")
        fig.text(bar.right + 12, y + 21, f"{v:.2f}", "value", snap=False)

fig.caption("In a busy month the model costs more than a c6i.xlarge. In a quiet one, the idle server does.")
fig.write()
