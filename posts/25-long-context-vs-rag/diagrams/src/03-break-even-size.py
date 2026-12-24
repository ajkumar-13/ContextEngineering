"""Post 25, section 7: dollars per day against the size of the corpus, cached load against RAG.

Run from the series root:  uv run python posts/25-long-context-vs-rag/diagrams/src/03-break-even-size.py
Writes posts/25-long-context-vs-rag/diagrams/03-break-even-size.svg.

Every plotted value is computed with the rates, sizes and functions of cost_latency.py (imported): 1,000 queries a
day on Claude Opus 5.6, 10 cache writes a day. RAG does not depend on the corpus size here, because the index and its
storage are not priced. The values that the post names are asserted.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
POST = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(POST / "snippets"))
from figkit import Figure, Box  # noqa: E402
import cost_latency as cl  # noqa: E402


def cached_day(corpus):
    """The cached route's day for a corpus of this size: writes, reads, questions and answers."""
    rest = cl.QUERIES * cl.long_call("none")[1]
    return (cl.WRITES * cl.dollars(corpus, cl.IN, cl.WRITE)
            + (cl.QUERIES - cl.WRITES) * cl.dollars(corpus, cl.IN, cl.READ) + rest)


XS = [0, 50_000, 100_000, 150_000, 200_000]
RAG = cl.QUERIES * cl.rag_call()
CACHED = [cached_day(x) for x in XS]
CROSS = cl.break_even(cl.IN, cl.READ, cl.WRITES)

assert abs(CACHED[-1] - sum(cl.day(cl.QUERIES, cl.WRITES))) < 1e-9
assert abs(cached_day(CROSS) - RAG) < 1e-9 and round(CROSS, -3) == 83_000
assert f"{RAG:.2f}" == "31.00" and f"{CACHED[0]:.1f}" == "10.4" and f"{CACHED[-1]:.2f}" == "60.00"
assert round(cl.break_even(cl.OLD_IN, cl.OLD_READ, cl.WRITES), -3) == 46_000

BODY = (POST / "index.md").read_text(encoding="utf-8")
for phrase in ("RAG stays at 31.", "rises from 10 dollars to 60 at 200,000 tokens", "crosses the RAG line at about 83,000",
               "the lines cross at about 83,000 tokens", "they cross at about 46,000"):
    assert phrase in BODY, phrase

fig = Figure(
    "03-break-even-size", "Below about 83,000 tokens, the cached load is cheaper",
    "A line chart of dollars per day against the size of the corpus, from 0 to 200,000 tokens, for 1,000 queries a day "
    "on Claude Opus 5.6 at illustrative sizes. RAG is a flat line at 31 dollars. The cached corpus, written 10 times a "
    "day, starts at 10 dollars, the price of the questions and answers, and rises in a straight line to 60 dollars. The "
    "lines cross at about 83,000 tokens, marked by a vertical line.",
    subtitle="Dollars per day, 1,000 queries, 10 cache writes, prices of Claude Opus 5.6. Illustrative sizes.",
    data_w=True)
fig.line_chart(
    Box(40, 104, 880, 360),
    [dict(xs=XS, ys=[RAG] * len(XS), color="turn", label="RAG", shape="circle"),
     dict(xs=XS, ys=CACHED, color="stable", label="cached corpus", shape="square")],
    x=(0, 200_000, XS), y=(0, 60, [0, 10, 20, 30, 40, 50, 60]),
    x_label="corpus size in tokens", y_label="dollars per day",
    fmt_x=lambda v: f"{int(v):,}", fmt_y=lambda v: f"{v:g}", label_w=160,
    ref_lines=[dict(x=CROSS, label="about 83,000")])
fig.caption("RAG is flat because its prompt has 5,000 tokens at every corpus size. The index itself is not priced.")
fig.write()
