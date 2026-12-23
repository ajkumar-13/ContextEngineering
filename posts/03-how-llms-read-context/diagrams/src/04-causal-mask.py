"""Post 03, section 3: the causal mask as a triangle, and why the rows of a shared prefix can be reused.

Run from the series root:  uv run python posts/03-how-llms-read-context/diagrams/src/04-causal-mask.py
Writes posts/03-how-llms-read-context/diagrams/04-causal-mask.svg.
A drawing of the rule, with eight tokens chosen for the picture. The one number, 36 pairs, is counted here.
"""
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Figure  # noqa: E402

N, K = 8, 5                                        # tokens in the picture; tokens both calls share
PAIRS = sum(j <= i for i in range(N) for j in range(N))
assert PAIRS == N * (N + 1) // 2 == 36

fig = Figure(
    "04-causal-mask", "Attention looks back, never forward",
    "A grid of 8 rows and 8 columns. A row is a token being computed, and a column is a token it may attend to. In "
    "row i the cells 1 to i are shaded, which makes a triangle of 36 shaded cells out of 64. Rows 1 to 5 are blue and "
    "use only columns 1 to 5, so they stay the same whatever tokens 6 to 8 say. Rows 6 to 8 are purple and look back "
    "at every token before them.",
    subtitle="One row for each token being computed. Shaded: the tokens it may attend to.",
    data_w=True)

CELL, X, Y = 40, 136, 144
g = fig.grid(X, Y, N, N, cell=CELL,
             fill=lambda i, j: None if j > i else ("stable-soft" if i < K else "user-soft"))
for i in range(N):
    fig.text(X - 12, Y + i * CELL + 25, str(i + 1), "tick", anchor="end")
    fig.text(X + i * CELL + CELL / 2, Y - 8, str(i + 1), "tick", anchor="middle")
fig.text(X, Y - 28, "may attend to token", "note")
fig.text(40, Y + 25, "token", "note")
g.window(0, 0, K, K, "stable")

TX = X + N * CELL + 40
fig.text(TX, Y + 72, "Rows 1 to 5 use only tokens 1 to 5.", "label", color="stable-ink")
fig.text(TX, Y + 96, "Whatever tokens 6 to 8 say, these rows", "note")
fig.text(TX, Y + 116, "come out the same.", "note")
fig.text(TX, Y + 240, "Rows 6 to 8 look back at everything", "label", color="user-ink")
fig.text(TX, Y + 264, "before them, so they depend on all of it.", "note")
fig.caption("8 tokens make 36 pairs, a little over half of the 64 cells.")
fig.write()
