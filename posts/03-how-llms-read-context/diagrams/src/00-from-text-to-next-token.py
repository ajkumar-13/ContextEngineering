"""Post 03 hero: the way of a prompt through the model, in the order of the post's sections.

Run from the series root:  uv run python posts/03-how-llms-read-context/diagrams/src/00-from-text-to-next-token.py
Writes posts/03-how-llms-read-context/diagrams/00-from-text-to-next-token.svg.
A drawing of the steps, not a measurement. The split of the example question is computed with tiktoken.
"""
import sys

import tiktoken

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Figure, Box  # noqa: E402

TEXT = "How many were hurt?"
enc = tiktoken.get_encoding("o200k_base")
PIECES = [enc.decode([i]) for i in enc.encode(TEXT)]
assert PIECES == ["How", " many", " were", " hurt", "?"], PIECES
N = len(PIECES)

fig = Figure(
    "00-from-text-to-next-token", "What happens between your text and the next token",
    "Four cards in a row, joined by arrows. Card 1, tokens, section 2: the question How many were hurt? is split into "
    "five tokens. Card 2, vectors, sections 2 and 4: each token becomes a row of numbers, and its position is added. "
    "Card 3, attention, sections 3, 5 and 6: a triangle in which each of the five tokens looks back at itself and the "
    "tokens before it. Card 4, the next token: one probability for each possible token, drawn as bars. A band below, "
    "the KV cache, section 7: the keys and values from attention are stored for the next token and the next call.",
    subtitle="Each step has a consequence for what you send, and in what order.",
    data_w=True)

W, GAP, TOP, H = 196, 32, 112, 252
cards = []
HEADS = ["Tokens", "Vectors, positions", "Attention", "The next token"]
NOTES = [("the unit you", "pay for", "Section 2"), ("numbers, with", "an order", "Sections 2 and 4"),
         ("each token", "looks back", "Sections 3, 5 and 6"), ("one probability", "per candidate", "the output")]
for i, (h, n) in enumerate(zip(HEADS, NOTES)):
    b = Box(40 + i * (W + GAP), TOP, W, H)
    fig.card(b.x, b.y, b.w, b.h)
    fig.text(b.x + 16, b.y + 28, h, "head")
    for k, line in enumerate(n):
        fig.text(b.x + 16, b.y + 200 + 20 * k, line, "note")
    cards.append(b)

RY, RH = TOP + 48, 24                              # five rows of 24, the same rows in all cards
for i, p in enumerate(PIECES):
    y = RY + i * RH
    c = Box(cards[0].x + 16, y + 2, 80, RH - 4)
    fig.fill(c, "neutral-soft", radius=4, fit=False)
    fig.outline(c, "ink-muted", radius=4)
    fig.text(c.x + 8, y + 17, p.strip(), "code")
fig.grid(cards[1].x + 44, RY, N, 5, cell=RH, fill=lambda i, j: "neutral-soft")
for i in range(N):
    fig.text(cards[1].x + 32, RY + i * RH + 17, str(i), "tick", anchor="end")
fig.grid(cards[2].x + 16, RY, N, N, cell=RH, fill=lambda i, j: "stable-soft" if j <= i else None)
with fig.data():
    for i, w in enumerate((24, 104, 48, 12, 32)):   # shapes only, no values
        fig.fill(Box(cards[3].x + 16, RY + i * RH + 4, w, RH - 8), "user-line" if w == 104 else "rule", fit=False)
fig.chain(cards)

band = Box(cards[2].x - 228, 412, W + 228, 48)
fig.card(band.x, band.y, band.w, band.h, color="stable")
fig.text(band.x + 16, band.y + 29, "KV cache: stored keys and values (Section 7)", "label")
fig.arrow((cards[2].cx, cards[2].bottom), (cards[2].cx, band.y))
fig.text(band.right + 16, band.y + 20, "kept for the next token", "note")
fig.text(band.right + 16, band.y + 40, "and the next call", "note")
fig.caption("The example text is split by tiktoken (o200k_base). The bars show no real values.")
fig.write()
