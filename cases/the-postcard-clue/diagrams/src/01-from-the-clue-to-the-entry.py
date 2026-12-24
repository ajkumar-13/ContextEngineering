"""Case "the postcard clue", figure 1 (hero): the ways of a clue to a reader, and four suspects.

Writes diagrams/01-from-the-clue-to-the-entry.svg. The case is invented, so the figure measures nothing. No layer of the window is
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
    "01-from-the-clue-to-the-entry", "One clue, three ways to a reader",
    "At the left the clue in the magazine's files. Three ways lead from it to the readers: the printed page, a letter by email, and "
    "the telephone. Below the readers stands the hint bot on the website, which they can ask. An arrow leads from the readers to the "
    "entry that they send in. The page, the letters, the readers and the bot have dashed outlines, because they are the suspects.",
    subtitle="175 readers sent in the same wrong word. A dashed card is a suspect.", height=540, data_w=True)


def suspect(b, head, lines):
    fig.outline(b, "ink-muted", width=1.5, dash="lead", radius=8)
    fig.text(b.x + 16, b.y + 32, head, "head")
    for j, line in enumerate(lines):
        fig.text(b.x + 16, b.y + 60 + j * 24, line, "note")


H = 104
clue = Box(32, 224, 144, H)
fig.card(clue.x, clue.y, clue.w, clue.h, heading="The clue", lines=["in the files of", "the magazine"], style="note")

page, letter, phone = (Box(232, 104 + i * 120, 200, H) for i in range(3))
suspect(page, "The printed page?", ["some copies with", "a misprint"])
suspect(letter, "The letters?", ["the clue copied", "wrongly"])
fig.card(phone.x, phone.y, phone.w, phone.h, heading="The telephone", lines=["the office reads", "the clue aloud"], style="note")

readers = Box(496, 152, 176, H)
bot = Box(496, 344, 176, H)
suspect(readers, "The readers?", ["read the clue", "too quickly"])
suspect(bot, "The hint bot?", ["a hint that", "leads astray"])
entry = Box(744, 152, 184, H)
fig.card(entry.x, entry.y, entry.w, entry.h, heading="The entry", lines=["one word of", "six letters"], style="note")

# one bracket from the clue to its three ways, and one from the ways to the readers
for spine, inner in ((204, "left"), (464, "right")):
    fig.edge((spine, page.cy), (spine, phone.cy), color="ink-muted", width=1.5)
    for b in (page, letter, phone):
        if inner == "left":
            fig.arrow((spine, b.cy), (b.x, b.cy))
        else:
            fig.edge((b.right, b.cy), (spine, b.cy), color="ink-muted", width=1.5)
fig.edge((clue.right, clue.cy), (204, clue.cy), color="ink-muted", width=1.5)
fig.arrow((464, readers.cy), (readers.x, readers.cy))
fig.arrow((readers.cx - 24, readers.bottom), (readers.cx - 24, bot.y))
fig.arrow((readers.cx + 24, bot.y), (readers.cx + 24, readers.bottom))
fig.arrow((readers.right, readers.cy), (entry.x, entry.cy))
fig.caption("Every reader got the clue in one of three ways. Some also asked the bot for a hint.")
fig.write()
