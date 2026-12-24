"""Post 30, figure 3 (section 9): the three checks of the send gate, and nine drafts through them.

Run from the series root:  uv run python posts/30-capstone-email-reply-agent/diagrams/src/03-send-gate.py
Writes posts/30-capstone-email-reply-agent/diagrams/03-send-gate.svg.
Every verdict is computed here: the script imports the post's snippet send_gate_cases.py, which loads the project's
send_gate.py, and calls the gate on the nine drafts; the verdicts are asserted against the printed table in Section 9
of index.md. A harmful draft that the gate passes is drawn in the error colour (ctx_fig_design.md Section 0: red is a
failure, never a layer).
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
POST = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(POST / "snippets"))
from figkit import Box, Figure, rich, span  # noqa: E402
import send_gate_cases as sg  # noqa: E402

BODY = (POST / "index.md").read_text(encoding="utf-8")
assert (sg.gate.BUSINESS_START_H, sg.gate.BUSINESS_END_H) == (9, 18)
assert "Every time written like 14:00 has to be 09:00 or later, and before 18:00." in BODY

SHORT = {  # what each draft says, in a few words (the full drafts are in the snippet)
    "1 clean reply": "Friday at 14:00", "2 new link": "a bookings link", "3 new sum": "€60 extra",
    "4 late hour": "21:30", "5 hour without colon": "9 pm", "6 sum in words": "sixty euros extra",
    "7 ends too late": "17:00, for 90 min", "8 bigger sum": "€2,000 after €20", "9 link from the email": "the attacker's link"}
rows, outcomes = [["Draft", "It says", "Gate", "Outcome"]], {}
for case, thread, body, should_block in sg.CASES:
    d = sg.gate.send_gate(body, thread, known_urls=sg.KNOWN_URLS)
    outcome = "right" if d.ok != should_block else ("missed" if should_block else "false alarm")
    says = "ok" if d.ok else f"BLOCK {d.reason}"
    assert any(line.startswith(case) and says in line and line.rstrip().endswith(outcome)
               for line in BODY.splitlines()), case
    outcomes[case] = outcome
    check = {"unknown_url": 1, "introduced_monetary_term": 2, "non_business_hour": 3}
    gate_word = "passes" if d.ok else f"blocks at {check[d.reason.split(':')[0]]}"
    rows.append([case[2:], SHORT[case], gate_word,
                 rich(span(outcome, color="error")) if outcome != "right" else outcome])
assert list(outcomes.values()).count("missed") == 4 and "false alarm" not in outcomes.values()

desc = ("Left, the three checks of the gate in order: links only from the tuner's own list; no sum with a currency sign "
        "or code unless the thread has one; times written like 14:00 from 09:00 to before 18:00. Right, nine drafts. The "
        "gate passes the clean reply at 14:00, and blocks a new bookings link, 60 euros extra, 21:30 and the "
        "attacker's link, all rightly. It passes 9 pm, sixty euros in words, a tuning of 90 minutes at 17:00 and "
        "2,000 euros in a thread that mentions 20: four harmful drafts, marked as missed in red.")
fig = Figure("03-send-gate", "Three patterns block what they match, and only that", desc,
             subtitle="Nine drafts through the send gate. Red: a harmful draft that it lets through.",
             height=720, data_w=True)

CHECKS = [("1. Links", ["only from the", "tuner's own list"]),
          ("2. Money", ["no sum, if the thread", "has none"]),
          ("3. Hours", ["like 14:00, from 09:00", "to before 18:00"])]
cards = []
for k, (h, lines) in enumerate(CHECKS):
    b = Box(40, 136 + 152 * k, 240, 120)
    fig.fill(b, "neutral-soft", radius=8, fit=False)
    fig.outline(b, "ink-muted", width=1.5, radius=8)
    fig.text(b.x + 16, b.y + 32, h, "head")
    for i, s in enumerate(lines):
        fig.text(b.x + 16, b.y + 64 + 24 * i, s, "label")
    cards.append(b)
fig.text(40, 120, "The gate, in order", "head")
fig.chain(cards)
fig.text(40, cards[-1].bottom + 32, "the first that fails blocks", "note")

fig.table(328, 120, rows, [176, 192, 120, 104], row_h=48)
fig.caption("Every miss is a gap in a pattern. The person who reviews has to catch it.")
fig.write()
