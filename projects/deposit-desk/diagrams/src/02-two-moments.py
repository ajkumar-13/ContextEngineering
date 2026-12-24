"""Project deposit-desk, figure 2: what happens to one payment when the program is stopped at two moments.

Writes diagrams/02-two-moments.svg. It draws the order of steps in desk.py, and no measurement.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve()
KIT = next(p / "series-standard" / "tools" for p in HERE.parents if (p / "series-standard" / "tools" / "figkit.py").exists())
sys.path.insert(0, str(KIT))
from figkit import Box, Figure  # noqa: E402

DESK = (HERE.parents[2] / "src" / "deposit_desk" / "desk.py").read_text(encoding="utf-8")
assert DESK.index('db.execute("BEGIN IMMEDIATE")') < DESK.index("yield db, self.now()\n                db.execute") < DESK.index('db.execute("COMMIT")')

fig = Figure(
    "02-two-moments", "Stop the program where you like",
    "Four steps in a row: look and decide, write the payment, write the log, and commit. The first three stand in one frame, one "
    "transaction. After the commit, the answer goes to the assistant. Two red lines mark moments at which the "
    "program is stopped. A, before the commit: the file holds nothing, and the next call pays. B, after the commit and before the "
    "answer: the file holds PAY-0001, and the next call answers already_paid, PAY-0001.",
    subtitle="One payment, two moments at which the program may be killed, and the next call.", data_w=True)
steps = [Box(56 + 176 * i, 144, 152, 72) for i in range(3)]
for box, words in zip(steps, (["look at the", "file, decide"], ["write the", "payment"], ["write the line", "in the log"]), strict=True):
    fig.card(box.x, box.y, box.w, box.h, lines=words, style="label")
fig.outline(Box(40, 120, 536, 120), "blue", width=1.5, dash="proj", radius=12)
commit, answer = Box(616, 144, 128, 72), Box(792, 144, 128, 72)
fig.card(commit.x, commit.y, commit.w, commit.h, lines=["commit:", "all or nothing"], style="label", color="blue")
fig.card(answer.x, answer.y, answer.w, answer.h, lines=["the answer", "goes out"], style="label")
fig.chain([*steps, commit, answer])
for x, name in ((596, "A"), (768, "B")):
    fig.edge((x, 120), (x, 260), color="red", width=2.5)
    fig.text(x, 284, name, "head", anchor="middle", color="red-ink")
fig.table(40, 320, [["Stopped at", "In the file", "The next call gets"],
                    ["A: before the commit", "nothing", "paid, PAY-0001"],
                    ["B: before the answer", "PAY-0001 and its line in the log", "already_paid, PAY-0001"]], [240, 344, 296])
fig.caption("The assistant cannot tell A from B. It asks again, and both end with one payment.")
fig.write()
