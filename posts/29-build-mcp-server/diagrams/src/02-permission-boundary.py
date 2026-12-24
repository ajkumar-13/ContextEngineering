"""Post 29, section 5: the permission boundary on repay_deposit, and what the tool returns for three calls.

Run from the series root (without the MCP SDK, the script starts itself again in an environment that has it):
    uv run python posts/29-build-mcp-server/diagrams/src/02-permission-boundary.py
Writes posts/29-build-mcp-server/diagrams/02-permission-boundary.svg.
Every result in the table is computed by calling the companion's repay_deposit (snippets/project/mcp-server-full/server.py)
and asserted against the body; the deposit (400) is read from its data/loans.json and the limit
(100) from REPAY_LIMIT. The four steps are section 5's: the host's approval is the specification's "human in
the loop" and the hosts' documentation as the body quotes them. The boundary in code is the emphasised card.
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
try:
    import mcp  # noqa: F401
except ImportError:  # the series environment has no MCP SDK: run this file again in a throwaway one
    import subprocess
    sys.exit(subprocess.run(["uv", "run", "--quiet", "--no-project", "--with", "mcp==2.3.0", "--with", "pydantic",
                             "python", "-X", "utf8", "-B", __file__]).returncode)

sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Figure, Box  # noqa: E402

POST = Path(__file__).resolve().parents[2]
COMP = POST / "snippets" / "project" / "mcp-server-full"
BODY = (POST / "index.md").read_text(encoding="utf-8")
sys.path.insert(0, str(COMP))
import server  # noqa: E402

LOANS = {o["id"]: o for o in json.loads((COMP / "data" / "loans.json").read_text(encoding="utf-8"))}
DEPOSIT = LOANS["LOAN-9004"]["deposit"]
assert DEPOSIT == 400 and LOANS["LOAN-9001"]["deposit"] == 150 and server.REPAY_LIMIT == 100

CALLS = [("LOAN-9001", 50), ("LOAN-9004", 160), ("LOAN-9001", 160)]
rows = []
for loan_id, amount in CALLS:
    r = server.repay_deposit(loan_id=loan_id, amount=amount, reason="tool returned")
    if r.ok:
        result, stop = f"ok, payment {r.payment_id}", "nothing"
    elif r.requires_confirmation:
        result, stop = "requires_confirmation: true", "the limit"
    else:
        result, stop = r.reason, "the deposit"
    rows.append((loan_id, f"{amount:,}", result, stop))
assert rows == [("LOAN-9001", "50", "ok, payment PAY-9001-50", "nothing"),
                ("LOAN-9004", "160", "requires_confirmation: true", "the limit"),
                ("LOAN-9001", "160", "amount_exceeds_deposit", "the deposit")], rows
for phrase in ("LOAN-9001 for 50 gives payment PAY-9001-50",
               "LOAN-9004 for 160 gives requires_confirmation true at the limit",
               "LOAN-9001 for 160 gives amount_exceeds_deposit at the deposit",
               "160 dollars is less than the deposit of 400 and more than the limit",
               '"SHOULD always be a human in the loop with the ability to deny tool invocations"',
               "The assistant calls `escalate_to_human`, and the treasurer answers"):
    assert phrase in BODY, phrase

desc = ("Four step cards joined by arrows. 1, the model proposes repay_deposit for LOAN-9004 with an amount of 160 "
        "dollars. 2, the host asks the user to approve or deny the call. 3, emphasised, the server checks in code "
        "whether the amount exceeds the deposit of 400 (no) and the limit of 100 (yes). 4, the treasurer "
        "decides, after escalate_to_human. Below, a table of three calls computed with the "
        "companion and the check that stopped each: LOAN-9001 for 50 returns ok with payment PAY-9001-50, stopped by "
        "nothing; LOAN-9004 for 160 returns requires_confirmation true, stopped at the limit; LOAN-9001 for "
        "160, whose deposit is 150, returns amount_exceeds_deposit, stopped at the deposit.")
fig = Figure("02-permission-boundary", "The model proposes; code decides", desc,
             subtitle="The way of one payment. The table is what repay_deposit returns for three calls.",
             data_w=True)

cols = [Box(40 + 228 * i, 120, 196, 160) for i in range(4)]  # four equal cards, 32 apart, filling 880
STEPS = [("1  Model proposes", [("code", "repay_deposit("), ("code", '"LOAN-9004", 160)')]),
         ("2  Host asks", [("label", "the user approves"), ("label", "or denies the call")]),
         ("3  Server checks", [("code", "160 > deposit?"), ("label", f"no, it is {int(DEPOSIT)}"),
                               ("code", "160 > 100?"), ("label", "yes: confirm")]),
         ("4  A person decides", [("code", "escalate_to_human"), ("label", "the treasurer"),
                                  ("label", "approves or refuses")])]
for i, (col, (heading, lines)) in enumerate(zip(cols, STEPS)):
    fig.fill(col, "surface" if i == 2 else "neutral-soft", radius=8, fit=False)
    if i == 2:
        fig.outline(col, "ink", width=2.5, radius=8)
    else:
        fig.outline(col, "border", radius=8)
    fig.text(col.x + 16, col.y + 28, heading, "head")
    for j, (style, s) in enumerate(lines):
        fig.text(col.x + 16, col.y + 60 + 24 * j, s, style)
fig.chain(cols)

fig.text(40, 328, "What repay_deposit returns", "head")
table = [["loan", "amount, dollars", "result", "stopped at"]] + [list(r) for r in rows]
fig.table(40, 344, table, [144, 160, 320, 256], col_align=["start", "end", "start", "start"])

fig.caption("The third card runs on every call, whatever was proposed and whoever clicked.")
fig.write()
