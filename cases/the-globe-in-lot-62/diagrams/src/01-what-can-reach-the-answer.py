"""Case "the globe in lot 62", figure 1 (hero): what the auction house has on the globe, the one request, and four suspects.

Writes diagrams/01-what-can-reach-the-answer.svg. The case is invented, so the figure measures nothing. The role colours
stand only on the six layers of the request; the suspects are dashed ink cards. The globe is drawn without a map.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
KIT = next(p / "series-standard" / "tools" for p in Path(__file__).resolve().parents
           if (p / "series-standard" / "tools" / "figkit.py").exists())
sys.path.insert(0, str(KIT))
from figkit import Box, Figure  # noqa: E402

fig = Figure(
    "01-what-can-reach-the-answer", "Four suspects, one request, one answer",
    "At the left a globe on its stand, with a suspect below it: an accident. Beside it three dashed cards, one below the other: "
    "the photos, the notes and the old catalogues, each a suspect. A bracket gathers them and points to the request, a stack of "
    "the six layers 01 to 06. An arrow leads from the request to the answer.",
    subtitle="A bidder was told that the globe has no damage. Where did that come from?", height=540, data_w=True)


def suspect(b, head, lines):
    fig.outline(b, "ink-muted", width=1.5, dash="lead", radius=8)
    fig.text(b.x + 16, b.y + 32, head, "head")
    for j, line in enumerate(lines):
        fig.text(b.x + 16, b.y + 60 + j * 24, line, "note")


# the globe on its stand
CX, CY, R = 112, 204, 64
fig.edge((CX, CY + R), (CX, CY + R + 28), color="ink-muted", width=1.5)
fig.edge((CX - 36, CY + R + 28), (CX + 36, CY + R + 28), color="ink-muted", width=1.5)
fig.node(CX, CY, R)
fig.ellipse(CX, CY, 28, R, color="ink-muted", fill=False)
fig.edge((CX - R, CY), (CX + R, CY), color="ink-muted")
fig.text(CX, 124, "Lot 62", "head", anchor="middle")
suspect(Box(32, 344, 160, 104), "An accident?", ["damaged after", "the photos"])

# three sources, each a suspect
SOURCES = [("The photos?", ["too small to", "show the damage"]), ("The notes?", ["something wrong", "was saved"]),
           ("The catalogues?", ["a text about", "another globe"])]
cards = []
for i, (head, lines) in enumerate(SOURCES):
    b = Box(232, 104 + i * 120, 176, 104)
    suspect(b, head, lines)
    cards.append(b)

# the request, a stack of the six layers of post 02
LAYERS = [("01 System prompt", "stable"), ("02 Tools", "stable"), ("03 Memory", "turn"), ("04 Retrieved chunks", "turn"),
          ("05 History", "history"), ("06 User instruction", "user")]
req = Box(472, 104, 232, 344)
fig.card(req.x, req.y, req.w, req.h, heading="The request")
for k, (name, role) in enumerate(LAYERS):
    band = Box(req.x + 16, req.y + 52 + k * 46, req.w - 32, 40)
    fig.fill(band, f"{role}-soft", radius=4, fit=False)
    fig.outline(band, f"{role}-line", radius=4)
    with fig.data():
        fig.text(band.x + 12, band.y + 25, name, "note", snap=False)
SPINE = 424                                         # one bracket for all three: which of them got in is the reader's question
fig.edge((SPINE, cards[0].cy), (SPINE, cards[-1].cy), color="ink-muted", width=1.5)
for b in cards:
    fig.edge((b.right, b.cy), (SPINE, b.cy), color="ink-muted", width=1.5)
fig.arrow((SPINE, cards[1].cy), (req.x, cards[1].cy))
ans = Box(768, 224, 160, 104)
fig.card(ans.x, ans.y, ans.w, ans.h, heading="The answer", lines=["read by a", "bidder abroad"], style="note")
fig.arrow((req.right, ans.cy), (ans.x, ans.cy))
fig.caption("Dashed: a suspect. Any of the four could have spoiled the answer.")
fig.write()
