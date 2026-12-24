"""Case "the bull in the Long Meadow", figure 1 (hero): the way from the day's sheet to a guest's phone, and four suspects.

Writes diagrams/01-from-the-sheet-to-the-guests.svg. The case is invented, so the figure measures nothing. The role colours
stand only on the six layers of the request; the suspects are dashed ink cards.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
KIT = next(p / "series-standard" / "tools" for p in Path(__file__).resolve().parents
           if (p / "series-standard" / "tools" / "figkit.py").exists())
sys.path.insert(0, str(KIT))
from figkit import Box, Figure  # noqa: E402

fig = Figure(
    "01-from-the-sheet-to-the-guests", "From the sheet to the guests, in five steps",
    "Five cards in a row, joined by arrows: the sheet, written at five; the export, which turns it into text; the request, drawn "
    "as a stack of the six layers 01 to 06; the model, which reads the request; the answer on a guest's phone. Below, in dashed "
    "outlines, a suspect stands under each of the first four cards: the sheet, the update, the cache and the model.",
    subtitle="A party of guests was sent to a field that nobody uses. Where did that field come from?", height=540, data_w=True)

STEPS = [("The sheet", ["written at five", "each morning"]), ("The export", ["turns the sheet", "into text"]),
         ("The request", []), ("The model", ["reads the", "whole request"]), ("The answer", ["on a guest’s", "phone"])]
SUSPECTS = [("The sheet?", ["a wrong field", "written down"]), ("The update?", ["a new export", "since Thursday"]),
            ("The cache?", ["a text from", "the spring"]), ("The model?", ["it made the", "field up"]), None]
LAYERS = [("01", "stable"), ("02", "stable"), ("03", "turn"), ("04", "turn"), ("05", "history"), ("06", "user")]

TOP, H, W, STEP = 112, 184, 160, 184
SUS_Y, SUS_H = 352, 112
boxes = []
for i, (head, lines) in enumerate(STEPS):
    x = 32 + i * STEP
    fig.card(x, TOP, W, H, heading=head, lines=lines, style="note")
    boxes.append(Box(x, TOP, W, H))
req = boxes[2]
for k, (num, role) in enumerate(LAYERS):            # the six layers of post 02, as a small stack
    band = Box(req.x + 16, TOP + 44 + k * 22, W - 32, 20)
    fig.fill(band, f"{role}-soft", radius=4, fit=False)
    fig.outline(band, f"{role}-line", radius=4)
    with fig.data():
        fig.text(band.cx, band.y + 15, num, "note", anchor="middle", snap=False)
fig.chain(boxes)
for i, s in enumerate(SUSPECTS):
    if s is None:
        continue
    b = Box(32 + i * STEP, SUS_Y, W, SUS_H)
    fig.outline(b, "ink-muted", width=1.5, dash="lead", radius=8)
    fig.text(b.x + 16, b.y + 32, s[0], "head")
    for j, line in enumerate(s[1]):
        fig.text(b.x + 16, b.y + 64 + j * 24, line, "note")
    fig.arrow((b.cx, SUS_Y), (b.cx, TOP + H), dash="proj")
fig.caption("Each suspect stands at the step where it could spoil the answer.")
fig.write()
