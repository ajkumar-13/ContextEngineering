"""Post 30 hero: the email reply agent's pipeline, with what the companion has and what a deployment adds.

Run from the series root:  uv run python posts/30-capstone-email-reply-agent/diagrams/src/00-hero-capstone-email-reply-agent.py
Writes posts/30-capstone-email-reply-agent/diagrams/00-hero-capstone-email-reply-agent.svg.
No numbers are drawn. The parts and their order (the gate's first run at drafting, then review, then the gate again,
then sending) are Sections 2 and 9 of index.md, asserted below; what the project contains is read from its files.
Solid outlines are parts that the project has, dashed outlines are live steps. Store cards carry the role band of the
layer they fill (01 stable blue, 03 and 04 turn orange); a blocked draft is red.
"""
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Box, Figure  # noqa: E402

POST = Path(__file__).resolve().parents[2]
ROOT = POST.parents[1]
BODY = (POST / "index.md").read_text(encoding="utf-8")
BODY = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", BODY)  # compare with link markup removed
SRC = POST / "snippets" / "project" / "email-reply-agent" / "src" / "emailbot"
for phrase in ("the one for Gmail is only a stub", "only a `reply_needed` thread goes to the **drafter**",
               "a person approves, edits or rejects each draft, and only an approved draft goes on, through the gate once more and out",
               "The runner saves the draft in a folder together with the verdict",
               "After approval, the gate has to run again"):
    assert phrase in BODY, phrase
assert "raise NotImplementedError" in (SRC / "mailbox" / "gmail.py").read_text(encoding="utf-8")
assert "class FakeMailbox" in (SRC / "mailbox" / "fake.py").read_text(encoding="utf-8")
RUN = (SRC / "run.py").read_text(encoding="utf-8")
assert 'if triage_out["bucket"] != "reply_needed":' in RUN and "decision = send_gate(body, msgs, known_urls=known_urls_from_env())" in RUN
assert "send_email" not in RUN and "messages().send" not in RUN

desc = ("A pipeline. A mailbox, a pretend one in the project or Gmail as a live step, feeds the triager, which sorts "
        "each thread into four buckets and has no tools. Three of the buckets get no draft. Threads marked reply_needed go "
        "to the drafter, which reads three stores: the system prompt for layer 01, the memory for layer 03 and the "
        "earlier replies for layer 04. It writes a draft, which carries the gate's first verdict. A person reviews it, a live step. "
        "An approved draft goes through the send gate in code and is then sent, a live step. A blocked draft goes back "
        "to the person. Solid outlines are in the project, dashed outlines are live steps.")
fig = Figure("00-hero-capstone-email-reply-agent", "The agent drafts; a person and a gate decide what is sent",
             desc, subtitle="Only threads that need a reply reach the drafter, and no draft leaves without review and gate.",
             height=720, data_w=True)


def box(b, heading, lines=(), live=False, band=None, emphasis=False):
    fig.fill(b, "surface" if live else "neutral-soft", radius=8, fit=False)
    if emphasis:
        fig.outline(b, "ink-muted", width=2.5, radius=8)
    else:
        fig.outline(b, "rule" if live else "border", width=1.5 if live else 1, dash="proj" if live else None, radius=8)
    top = b.y
    if band:
        fig.fill(Box(b.x + 8, b.y + 8, b.w - 16, 8), band, radius=4, fit=False)
        top += 8
    fig.text(b.x + 16, top + 32, heading, "head")
    for i, s in enumerate(lines):
        fig.text(b.x + 16, top + 56 + 24 * i, s, "label" if i == 0 else "note")
    return b


# row A: mailbox, triager, drafter, draft
fake = box(Box(40, 128, 152, 88), "Mailbox", ["pretend, in files"])
gmail = box(Box(40, 264, 152, 88), "Gmail driver", ["stub; live step"], live=True)
tri = box(Box(240, 128, 152, 88), "Triager", ["four buckets", "no tools"])
dra = box(Box(504, 128, 176, 88), "Drafter", ["layers 01 to 06", "one request"], emphasis=True)
dft = box(Box(728, 128, 192, 88), "Draft", ["with first verdict"])
fig.arrow((fake.right + 2, fake.cy), (tri.x - 2, fake.cy))
fig.arrow((gmail.right + 2, gmail.cy), (tri.x - 2, tri.y + 76), dash="proj")
fig.arrow((tri.right + 2, tri.cy), (dra.x - 2, dra.cy), label="reply_needed")
fig.arrow((dra.right + 2, dra.cy), (dft.x - 2, dft.cy))
fig.text(tri.x, tri.bottom + 28, "other three buckets:", "note")
fig.text(tri.x, tri.bottom + 52, "no draft", "note")

# row B: the drafter's stores, each with the role band of the layer it fills
stores = [box(Box(240 + 152 * k, 440, 136, 112), h, lines, band=r) for k, (h, lines, r) in enumerate([
    ("Prompt", ["layer 01", "five blocks"], "stable"),
    ("Memory", ["layer 03", "three tables"], "turn"),
    ("Replies", ["layer 04", "search index"], "turn")])]
for k, s in enumerate(stores):
    fig.arrow((s.cx, s.y - 2), (dra.x + 32 + 56 * k, dra.bottom + 2))

# right column: review, gate, send
rev = box(Box(728, 288, 192, 88), "Human review", ["approve, edit, reject"], live=True)
gate = box(Box(728, 448, 192, 88), "Send gate", ["three checks in code"], emphasis=True)
snd = box(Box(728, 592, 192, 56), "Send", [], live=True)
fig.text(snd.x + 72, snd.y + 32, "Gmail; live step", "note")
fig.arrow((dft.cx, dft.bottom + 2), (rev.cx, rev.y - 2), dash="proj")
fig.arrow((rev.cx, rev.bottom + 2), (gate.cx, gate.y - 2), label="approved", dash="proj")
fig.arrow((gate.x - 2, gate.cy), (rev.x - 2, rev.cy), via=[(696, gate.cy), (696, rev.cy)], color="error")
fig.text(688, (gate.cy + rev.cy) // 2 + 4, "blocked", "note", anchor="end", color="error")
fig.arrow((gate.cx, gate.bottom + 2), (snd.cx, snd.y - 2), label="passes", dash="proj")

fig.legend(40, 608, [dict(color="border", label="in the project", mark="outline"),
                     dict(color="rule", label="live step", mark="dashed-outline")], direction="row")
fig.caption("The model only writes drafts. A person and the gate stand between every draft and the outbox.")
fig.write()
