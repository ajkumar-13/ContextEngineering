"""Project deposit-desk, hero: the assistant and the people use different doors to the same records.

Writes diagrams/01-two-doors.svg. The tools and commands are read from the package and checked here.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve()
KIT = next(p / "series-standard" / "tools" for p in HERE.parents if (p / "series-standard" / "tools" / "figkit.py").exists())
sys.path.insert(0, str(KIT))
from figkit import Box, Figure  # noqa: E402

SRC = HERE.parents[2] / "src" / "deposit_desk"
server, cli = ((SRC / name).read_text(encoding="utf-8") for name in ("server.py", "cli.py"))
TOOLS, PEOPLE = ["find_loans", "repay_deposit", "leave_note"], ["lend", "returned", "treasurer"]
assert server.count("@mcp.tool(") == 3 and all(f"def {t}(" in server for t in TOOLS)
assert all(f'add_parser("{c}"' in cli for c in PEOPLE)

fig = Figure(
    "01-two-doors", "The assistant asks, and people say what is true",
    "On the left, the assistant has three tools: find_loans, repay_deposit and leave_note. An arrow named asks leads to six rules "
    "in the middle. On the right, people have commands such as lend, returned and treasurer. An arrow named records leads from "
    "them to the desk's file, which lies below the rules and holds loans, requests, payments and the log. The rules take "
    "their facts from the file, write the result there, and answer the assistant: paid, waiting for the treasurer, or refused.",
    subtitle="Two doors to one file. Only the door on the right can say that a tool is back.", data_w=True)
left, right = Box(40, 120, 232, 184), Box(688, 120, 232, 184)
fig.card(left.x, left.y, left.w, left.h, heading="The assistant", lines=TOOLS, style="code", color="blue")
fig.text(left.x + 16, 284, "over MCP", "note")
fig.card(right.x, right.y, right.w, right.h, heading="People", lines=PEOPLE, style="code", color="purple")
fig.text(right.x + 16, 284, "at a keyboard", "note")
rules = Box(352, 120, 256, 184)
fig.card(rules.x, rules.y, rules.w, rules.h, heading="Six rules", style="label",
         lines=["the tool is back,", "the sum is right,", "within the limits"])
fig.outline(rules, "ink", width=2.5, radius=8)
fig.text(rules.x + 16, 284, "checked on every call", "note")
file = Box(352, 352, 256, 108)
fig.card(file.x, file.y, file.w, file.h, heading="The desk's file", lines=["loans, requests,", "payments, log"], style="note", color="orange")
fig.arrow((left.right, 188), (rules.x, 188), label="asks")
fig.arrow((rules.x, 244), (left.right, 244), label="answer")
fig.arrow((right.cx, right.bottom), (file.right, 408), via=((right.cx, 408),), label="record", side="below")
fig.arrow((440, file.y), (440, rules.bottom), label="facts", side="left")
fig.arrow((520, rules.bottom), (520, file.y), label="result", side="right")
fig.text(left.x, 376, "Three answers: paid,", "label")
fig.text(left.x, 400, "waiting for the treasurer,", "label")
fig.text(left.x, 424, "or refused, with the reason", "label")
fig.caption("The assistant names a loan and a sum. The file decides whether it is paid.")
fig.write()
