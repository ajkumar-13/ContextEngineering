"""Post 24, section 5: one erasure request fanned out to every store, against a deletion that stops at memory.

Run from anywhere:  python posts/24-privacy-and-governance/diagrams/src/03-erasure-fan-out.py
Writes posts/24-privacy-and-governance/diagrams/03-erasure-fan-out.svg.
Every count is computed here by governed_stores.py (loaded with runpy), repeating the steps of its main():
the memory gate, the retention rule, then count_copies() before, after a memory-only deletion, and after erase().
The counts are asserted against the table that the body quotes.
"""
import runpy
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Figure, Box  # noqa: E402

POST = Path(__file__).resolve().parents[2]
BODY = (POST / "index.md").read_text(encoding="utf-8")
M = runpy.run_path(str(POST / "snippets" / "governed_stores.py"), run_name="snippet")
audit = []
memory = [r for r in M["CANDIDATES"] if M["check_memory_write"](r) is None]
chunks, manifest, index = M["build"](M["DOCS"])
traces, vault = M["apply_retention"](M["TRACES"], M["VAULT"], audit)
WHO = {"u-017", "Priya Raman", "priya.raman@example.com"}
stores = {"memory rows": memory, "documents": M["DOCS"], "chunks": chunks, "cached answers": M["CACHE"],
          "traces": traces, "vault entries": vault, "test cases": M["FIXTURES"], "manifest": manifest, "index": index}
before = M["count_copies"](WHO, "tenant-a", stores)
partial = M["count_copies"](WHO, "tenant-a", dict(stores, **{"memory rows": [r for r in memory if r["subject"] != "u-017"]}))
after = M["count_copies"](WHO, "tenant-a", M["erase"]("r-01", "tenant-a", "u-017", WHO, stores, audit))
for s in before:
    assert f"  {s:<14} {before[s]:>7} {partial[s]:>12} {after[s]:>8}" in BODY, s
total, left = sum(before.values()), sum(partial.values())
assert (total, left) == (14, 12) and not any(after.values())
assert "Delete the two memory rows, and twelve copies stay." in BODY

FOUND = {"memory rows": "the subject field", "documents": "their list of people",
         "chunks": "the manifest", "cached answers": "the chunks they used",
         "traces": "user, vault, text", "vault entries": "the values",
         "test cases": "the trace they came from"}
NAMES = {"memory rows": "Memory rows", "documents": "Source documents", "chunks": "Chunks and index",
         "cached answers": "Cached answers", "traces": "Trace store", "vault entries": "Vault entries",
         "test cases": "Test cases"}

desc = ("One erasure request for u-017 (Priya Raman, tenant-a) goes to seven stores and the provider. Counts are "
        "before, after a deletion that stops at the memory store, and after the fan-out: "
        + "; ".join(f"{NAMES[s]}, found through {FOUND[s]}: {before[s]}, {partial[s]}, {after[s]}" for s in before)
        + f". All copies: {total}, {left}, 0. The provider's copy is drawn dashed: its retention terms apply.")

fig = Figure("03-erasure-fan-out", "An erasure has to reach every copy", desc,
             subtitle="One customer of shop A in governed_stores.py: how many items in each store still lead to the person.",
             height=720, data_w=True)

RX0, RX1, RH, RG, RY = 248, 920, 48, 8, 136
rows = list(before) + ["provider"]
mid = RY + (len(rows) * (RH + RG) - RG) // 2
req = Box(40, mid - 52, 168, 104)
fig.fill(req, "surface", radius=8, fit=False)
fig.outline(req, "ink", radius=8, width=2.5)
fig.text(56, req.y + 36, "Erasure request", "head")
fig.text(56, req.y + 60, "u-017", "code")
fig.text(56, req.y + 84, "Priya Raman", "note")

COL = {"before": 696, "memory only": 800, "fan-out": 904}     # right edges of the number columns
fig.text(RX0 + 16, RY - 12, "store", "note")
fig.text(RX0 + 192, RY - 12, "found through", "note")
for name, x in COL.items():
    fig.text(x, RY - 12, name, "note", anchor="end")
for i, s in enumerate(rows):
    y = RY + i * (RH + RG)
    b = Box(RX0, y, RX1 - RX0, RH)
    prov = s == "provider"
    fig.fill(b, "surface", radius=8, fit=False)
    fig.outline(b, "rule" if prov else "border", radius=8, dash="proj" if prov else None)
    fig.text(RX0 + 16, y + 30, "Provider's copy" if prov else NAMES[s], "label")
    if prov:
        fig.text(RX0 + 192, y + 30, "out of our hands: its own terms decide", "note")
    else:
        fig.text(RX0 + 192, y + 30, FOUND[s], "note")
        fig.text(COL["before"], y + 30, str(before[s]), "label", anchor="end")
        fig.text(COL["memory only"], y + 30, str(partial[s]), "value", anchor="end",
                 color="error-ink" if partial[s] else None)
        fig.text(COL["fan-out"], y + 30, str(after[s]), "value", anchor="end")
    fig.arrow(req.anchor("right", 0.5), (RX0 - 2, y + RH // 2), dash="proj" if prov else None)

ly = RY + len(rows) * (RH + RG) + 20
fig.text(RX0 + 16, ly, "All copies in our stores", "label")
fig.text(COL["before"], ly, str(total), "label", anchor="end")
fig.text(COL["memory only"], ly, str(left), "value", anchor="end", color="error-ink")
fig.text(COL["fan-out"], ly, "0", "value", anchor="end")

fig.caption("Memory only: the two memory rows are deleted, and nothing else.")
fig.write()
