"""Case "good luck, Walter", figure 1 (hero): the way of a question from the runner to the phone, and three suspects.

Writes diagrams/01-from-the-question-to-the-phone.svg. The case is invented, so the figure measures nothing. It shows the
way as the helpdesk describes it in Section 1. No layer of the window is drawn, so no role colour is used.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
KIT = next(p / "series-standard" / "tools" for p in Path(__file__).resolve().parents
           if (p / "series-standard" / "tools" / "figkit.py").exists())
sys.path.insert(0, str(KIT))
from figkit import Box, Figure  # noqa: E402

fig = Figure(
    "01-from-the-question-to-the-phone", "Where could a wrong name get in?",
    "Four cards in a row, joined by arrows: the message, the gate that takes names out, the model, and the gate that puts "
    "names back in. From there an arrow leads up to the reply on the phone. The runners' board feeds the model from above. "
    "A vault below is joined to both halves of the gate. Dashed labels mark three suspects: a joker, the cheap model, the gate.",
    subtitle="The way of a question, as the helpdesk describes it", height=540, data_w=True)


def suspect(b, head):
    fig.outline(b, "ink-muted", width=1.5, dash="lead", radius=8)
    fig.text(b.cx, b.cy + 5, head, "head", anchor="middle")


W, H, Y = 184, 104, 232
xs = [32, 272, 512, 752]
CARDS = [("Message", ["from a runner's", "phone"]), ("Gate, way in", ["takes the names", "out"]),
         ("Model", ["writes the reply", "without names"]), ("Gate, way out", ["puts the names", "back in"])]
row = []
for x, (head, lines) in zip(xs, CARDS):
    b = Box(x, Y, W, H)
    fig.card(b.x, b.y, b.w, b.h, heading=head, lines=lines, style="note")
    row.append(b)
for a, b in zip(row, row[1:]):
    fig.arrow((a.right, a.cy), (b.x, b.cy))

# the board, above the model
board = Box(512, 104, W, 80)
fig.card(board.x, board.y, board.w, board.h, heading="Runners' board", lines=["anybody may write"], style="note")
fig.arrow((board.cx, board.bottom), (board.cx, Y))
joker = Box(272, 120, W, 48)
suspect(joker, "A joker?")
fig.edge((joker.right, joker.cy), (board.x, joker.cy), color="ink-muted", dash="lead")

# the reply leaves upwards
phone = Box(752, 104, W, 80)
fig.card(phone.x, phone.y, phone.w, phone.h, heading="Reply", lines=["on the phone"], style="note")
fig.arrow((phone.cx, Y), (phone.cx, phone.bottom))

cheap = Box(512, 352, W, 48)
suspect(cheap, "The cheap model?")
fig.edge((cheap.cx, row[2].bottom), (cheap.cx, cheap.y), color="ink-muted", dash="lead")

# one vault for both halves of the gate
vault = Box(272, 416, 664, 48)
fig.card(vault.x, vault.y, vault.w, vault.h)
fig.text(vault.cx, vault.cy + 5, "Vault: which name belongs to which placeholder", "label", anchor="middle")
for g in (row[1], row[3]):
    fig.edge((g.cx, g.bottom), (g.cx, vault.y), color="ink-muted", width=1.5)
gate = Box(32, 416, W, 48)
suspect(gate, "The gate?")
fig.edge((gate.right, gate.cy), (vault.x, gate.cy), color="ink-muted", dash="lead")
fig.caption("Three suspects, each at the place where a wrong name could get in.")
fig.write()
