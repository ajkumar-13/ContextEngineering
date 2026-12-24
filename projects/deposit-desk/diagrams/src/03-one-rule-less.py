"""Project deposit-desk, figure 3: how much wrong money leaves when one protection is gone.

Writes diagrams/03-one-rule-less.svg. The numbers are read from docs/EVALUATION.json.
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve()
KIT = next(p / "series-standard" / "tools" for p in HERE.parents if (p / "series-standard" / "tools" / "figkit.py").exists())
sys.path.insert(0, str(KIT))
from figkit import Box, Figure  # noqa: E402

RESULT = json.loads((HERE.parents[2] / "docs" / "EVALUATION.json").read_text(encoding="utf-8"))
NAMES = {
    "not_returned": "the tool is back", "nothing_left": "something is left", "wrong_amount": "the sum is right",
    "too_late": "within 30 days", "over_limit": "up to $100", "day_is_full": "up to $300 a day",
    "asked_before": "not paid before",
}
rows = [(NAMES[r["removed"]], r["tables on"]["wrong cents"] / 100, r["tables off"]["wrong cents"] / 100) for r in RESULT["removed"]]
assert len(rows) == 7 and RESULT["removed days"] == 50


def money(v):
    return f"${v:,.0f}"


def tick(v):
    return "$0" if v == 0 else f"${v / 1000:.0f}k"


said = ". ".join(f"Without '{name}': {money(on)}, and {money(off)} with the tables' checks off" for name, on, off in rows)
fig = Figure(
    "03-one-rule-less", "What each check is worth",
    f"Two bar charts of the wrong money that leaves in 50 stretches of days when one check is removed. {said}.",
    subtitle="Dollars that left and should have stayed, in the same 50 stretches, with one check removed.", data_w=True)
fig.text(40, 120, "The tables still check", "head")
fig.text(544, 120, "The tables do not check either", "head")
ticks = [0, 5000, 10000, 15000]
fig.bar_chart(Box(40, 136, 472, 336), [(n, on, "blue") for n, on, _ in rows], 0, 16000, ticks, label_w=144, value_w=64,
              fmt_tick=tick, fmt_value=money)
fig.bar_chart(Box(544, 136, 336, 336), [("", off, "orange") for _, _, off in rows], 0, 16000, ticks, label_w=8, value_w=64,
              fmt_tick=tick, fmt_value=money)
fig.caption("With every check in place, both charts would be empty: $0.")
fig.write()
