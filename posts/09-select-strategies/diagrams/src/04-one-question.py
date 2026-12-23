"""Post 09, section 4: one question through candidate generation, fusion and re-ranking.

Run from anywhere:  python posts/09-select-strategies/diagrams/src/04-one-question.py
Writes posts/09-select-strategies/diagrams/04-one-question.svg.
Every list and score is computed here by select_pipeline.py for its question q2 ("What does E-4012 mean?") on the
toy corpus; the lists, scores and counts that the post quotes are asserted below.
"""
import runpy
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Figure, Box  # noqa: E402

POST = Path(__file__).resolve().parents[2]
BODY = (POST / "index.md").read_text(encoding="utf-8")
M = runpy.run_path(str(POST / "snippets" / "select_pipeline.py"), run_name="snippet")
N, K, RRF_K = M["TOP_N"], M["TOP_K"], M["RRF_K"]
q2 = next(q for q in M["QUERIES"] if q["id"] == "q2")
QUESTION, RELEVANT = q2["asked"], q2["relevant"]

bm25 = M["bm25_rank"](QUESTION, M["N_EACH"])
dense = M["dense_rank"](QUESTION, M["N_EACH"])
fused = M["rrf"](bm25, dense)[:N]
reranked = M["rerank"](QUESTION, fused)
score = {d: sum(1 / (RRF_K + r.index(d) + 1) for r in (bm25, dense) if d in r) for d in fused}

assert f"- **BM25:** {', '.join(bm25)}\n" in BODY
assert f"- **Dense:** {', '.join(dense)}\n" in BODY
assert fused[:4] == ["d17", "d11", "d16", "d10"] and reranked[:3] == ["d17", "d11", "d10"]
assert [f"{score[d]:.4f}" for d in fused[:4]] == ["0.0320", "0.0310", "0.0164", "0.0161"]
for s in ("0.0320", "0.0310", "0.0164", "0.0161"):
    assert s in BODY, s
hits = {name: sum(d in RELEVANT for d in lst[:K]) for name, lst in (("fused", fused), ("reranked", reranked))}
assert hits == {"fused": 2, "reranked": 3}

COLS = [("BM25", "by words", bm25), ("Dense", "by meaning", dense), ("Fused", "RRF score", fused),
        ("Re-ranked", "question and article together", reranked)]
desc = (f"Four ranked lists for the question {QUESTION!r} on the toy corpus, best at the top. "
        f"Relevant articles, {', '.join(sorted(RELEVANT))}, are shaded. ")
desc += " ".join(f"{name}: {', '.join(lst)}." for name, _, lst in COLS)
desc += (f" A dashed line under rank {K} of the last two lists marks what is packed: {hits['fused']} of {K} are relevant "
         f"after fusion, {hits['reranked']} of {K} after re-ranking.")

fig = Figure("04-one-question", "Fusion lets a wrong article in, the reranker sends it down", desc,
             subtitle=f"\u201c{QUESTION}\u201d on the toy corpus. Best at the top; relevant articles are shaded.",
             data_w=True)

X0, W, GAP, TOP, H, STEP = 80, 168, 48, 168, 32, 40
xs = [X0 + i * (W + GAP) for i in range(4)]
for r in range(N):
    fig.text(40, TOP + r * STEP + 22, str(r + 1), "note")
for (name, how, lst), x in zip(COLS, xs):
    fig.text(x, 128, name, "head")
    fig.text(x, 148, how, "note")
    for r, d in enumerate(lst):
        b = Box(x, TOP + r * STEP, W, H)
        good = d in RELEVANT
        fig.fill(b, "turn-soft" if good else "neutral-soft", radius=6, fit=False)
        fig.outline(b, "turn" if good else "border", radius=6, width=1.5 if good else 1)
        fig.text(x + 16, b.y + 21, d, "label", bold=good)
        if name == "Fused":
            fig.text(b.right - 16, b.y + 21, f"{score[d]:.4f}", "label", anchor="end")

cut = TOP + K * STEP - 4
fig.edge((xs[2] - 8, cut), (xs[3] + W + 8, cut), color="ink-muted", dash="lead")
fig.text(xs[2], TOP + N * STEP + 24, f"top {K}: {hits['fused']} relevant", "label")
fig.text(xs[3], TOP + N * STEP + 24, f"top {K}: {hits['reranked']} relevant", "label")
fig.text(40, 472, f"Dashed line: the cut after rank {K}. What stands above it is packed.", "note")
fig.caption("d10 defines the code. The dense stand-in misses it, and d16, about another error, takes its place.")
fig.write()
