"""Case "the night ferry", figure 1 (hero): the way of an amount from the archive to the bench, and four suspects.

Writes diagrams/01-from-the-archive-to-the-bench.svg. The case is invented, so the figure measures nothing. No layer of the window is
drawn, so every card is neutral; the suspects are dashed ink cards.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
KIT = next(p / "series-standard" / "tools" for p in Path(__file__).resolve().parents
           if (p / "series-standard" / "tools" / "figkit.py").exists())
sys.path.insert(0, str(KIT))
from figkit import Box, Figure  # noqa: E402

fig = Figure(
    "01-from-the-archive-to-the-bench", "From the archive to the bench, in five steps",
    "Five cards in a row, joined by arrows: the archive, with the scanned formula cards; the search, which finds texts for a "
    "request; the assistant, which talks with the perfumer; the helper, which writes the batch sheet; the bench, where the amounts "
    "are weighed. Below, in dashed outlines, a suspect stands under four of the cards: the scan under the archive, the summary under "
    "the assistant, the helper under the helper, and the bench under the bench.",
    subtitle="The amount on Friday’s sheet stands on no card. Where did it come from?", height=540, data_w=True)

STEPS = [("The archive", ["formula cards,", "scanned"]), ("The search", ["finds texts for", "a request"]),
         ("The assistant", ["talks with the", "perfumer"]), ("The helper", ["writes the", "batch sheet"]),
         ("The bench", ["weighs and", "mixes"])]
SUSPECTS = [("The scan?", ["a figure read", "wrongly"]), None, ("The summary?", ["a long talk", "made short"]),
            ("The helper?", ["a wrong", "calculation"]), ("The bench?", ["a wrong", "weight"])]

TOP, H, W, STEP = 128, 112, 160, 184
SUS_Y = 320
boxes = []
for i, (head, lines) in enumerate(STEPS):
    x = 32 + i * STEP
    fig.card(x, TOP, W, H, heading=head, lines=lines, style="note")
    boxes.append(Box(x, TOP, W, H))
fig.chain(boxes)
for i, s in enumerate(SUSPECTS):
    if s is None:
        continue
    b = Box(32 + i * STEP, SUS_Y, W, H)
    fig.outline(b, "ink-muted", width=1.5, dash="lead", radius=8)
    fig.text(b.x + 16, b.y + 32, s[0], "head")
    for j, line in enumerate(s[1]):
        fig.text(b.x + 16, b.y + 64 + j * 24, line, "note")
    fig.arrow((b.cx, SUS_Y), (b.cx, TOP + H), dash="proj")
fig.caption("Each suspect stands at the step where it could spoil an amount.")
fig.write()
