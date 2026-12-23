"""Post 15, section 4: what a selection step does to the tokens and to the price of a tool catalogue.

Run from anywhere:  uv run python posts/15-tools-and-mcp/diagrams/src/03-selection-budget.py
Writes posts/15-tools-and-mcp/diagrams/03-selection-budget.svg.
Every number is computed by catalogue_budget.py (its catalogues, its select_tools on its TURN, the companion's
catalog_tokens estimate and catalog_cost_usd at the Claude Sonnet 5.6 prices, Anthropic "Pricing", consulted 23
December 2026) and asserted against the text of section 4. The catalogue read from the cache takes the role of the stable layers.
"""
import runpy
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Figure, Box  # noqa: E402

POST = Path(__file__).resolve().parents[2]
SNIP = runpy.run_path(str(POST / "snippets" / "catalogue_budget.py"), run_name="figure")
tokens, cost = SNIP["catalog_tokens"], SNIP["catalog_cost_usd"]
RICH, THIN, CHOSEN = tokens(SNIP["CATALOGUE"]), tokens(SNIP["THIN"]), tokens(SNIP["CHOSEN"])
FULL_NEW, FIVE_NEW, FULL_CACHED = (1000 * cost(t, p) for t, p in (
    (SNIP["CATALOGUE"], SNIP["INPUT"]), (SNIP["CHOSEN"], SNIP["INPUT"]), (SNIP["CATALOGUE"], SNIP["CACHE_READ"])))
BODY = (POST / "index.md").read_text(encoding="utf-8")
assert (RICH, THIN, CHOSEN) == (6348, 2430, 681)
assert (f"{FULL_NEW:.2f}", f"{FIVE_NEW:.2f}", f"{FULL_CACHED:.2f}") == ("12.70", "1.36", "0.63")
for phrase in (f"| 50 rich tools | {RICH:,} | {FULL_NEW / 1000:.6f} |",
               f"| 50 thin tools, summaries only | {THIN:,} |",
               f"| 5 rich tools, selected | {CHOSEN} | {FIVE_NEW / 1000:.6f} |",
               f"The cached catalogue costs {FULL_CACHED / 1000:.6f} dollars a call, the five selected tools {FIVE_NEW / 1000:.6f}",
               "Selection keeps 10.7 percent of the tokens"):
    assert phrase in BODY, phrase
assert FIVE_NEW / FULL_CACHED > 2 and round(100 * CHOSEN / RICH, 1) == 10.7

desc = (f"Two bar charts for the toy catalogue on Claude Sonnet 5.6. Left, estimated tokens per call: 50 rich tools "
        f"{RICH:,}, 50 thin tools {THIN:,}, 5 selected tools {CHOSEN}. Right, dollars per 1,000 calls for the "
        f"definitions alone: 50 rich tools uncached {FULL_NEW:.2f}, 5 selected tools uncached {FIVE_NEW:.2f}, and "
        f"50 rich tools read from the cache {FULL_CACHED:.2f}.")
fig = Figure("03-selection-budget", "A tenth of the tokens, twice the cached price", desc,
             subtitle="A toy catalogue of fifty tools on Claude Sonnet 5.6; tokens estimated at four characters each.",
             height=540, data_w=True)

left, right = fig.row(2)
body = fig.panel(left, "Estimated tokens per call")
fig.bar_chart(Box(body.x, body.y, body.w, 336),
              [("50 rich", RICH, "ink"), ("50 thin", THIN, "ink"), ("5 selected", CHOSEN, "ink")],
              0, 8000, [0, 4000, 8000], fmt=lambda v: f"{v:,.0f}", label_w=96, value_w=56, axis_label="tokens")
body = fig.panel(right, "Dollars per 1,000 calls")
fig.bar_chart(Box(body.x, body.y, body.w, 336),
              [("50 rich, new", FULL_NEW, "ink"), ("5 selected, new", FIVE_NEW, "ink"),
               ("50 rich, cached", FULL_CACHED, "stable")],
              0, 15, [0, 5, 10, 15], fmt_tick=lambda v: f"{v:.0f}", fmt_value=lambda v: f"{v:.2f}",
              label_w=128, value_w=56, axis_label="dollars, tool definitions only")

fig.caption("New tokens pay the full input price; cached tokens pay a twentieth of it.")
fig.write()
