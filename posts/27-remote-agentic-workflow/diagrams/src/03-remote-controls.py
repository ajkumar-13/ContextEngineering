"""Post 27, section 7: every control on a remote agent box, and what enforces it outside the prompt.

Run from the series root:  uv run python posts/27-remote-agentic-workflow/diagrams/src/03-remote-controls.py
Writes posts/27-remote-agentic-workflow/diagrams/03-remote-controls.svg.

No numbers. The seven rows are the controls of sections 3 and 7 (security group, key-only SSH with MFA or EC2
Instance Connect, the instance role, the hook deny-list, read-only mounts, staging-only credentials, the audit
log); the phrases are asserted against the body. A table, as ctx_fig_design.md Section 4 draws grids: words, no
glyphs, neutral.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Figure  # noqa: E402

POST = Path(__file__).resolve().parents[2]
BODY = (POST / "index.md").read_text(encoding="utf-8")
for phrase in ("its **security group**, is stateful", "EC2 Instance Connect", "**Multi-factor authentication (MFA) on SSH,**",
               "The **instance role**", "**A deny-list of dangerous commands, in a hook:**",
               "**Read-only mounts**", "**No production credentials,**",
               "**An audit log**", "Each control is enforced outside the model"):
    assert phrase in BODY, phrase

ROWS = [
    ["What is fenced", "The control", "Enforced by"],
    ["Who can reach the box", "security group: SSH from a known range", "the cloud network"],
    ["How a person logs in", "keys only, MFA, or Instance Connect", "sshd and AWS"],
    ["Which AWS services it may use", "a scoped instance role", "AWS"],
    ["What the agent may run", "a deny-list hook", "the host, before the tool"],
    ["What it may write", "read-only mounts", "the filesystem"],
    ["What it can deploy", "staging credentials only", "the CI/CD pipeline"],
    ["What it did", "an audit log of every command", "storage outside its reach"],
]
desc = ("A table of seven rows and three columns: what is fenced, the control, and what enforces it. Who can "
        "reach the box: a security group allowing SSH from a known range, enforced by the cloud network. How a "
        "person logs in: keys only, MFA, or EC2 Instance Connect, enforced by sshd and AWS. Which AWS services "
        "it may use: a scoped instance role, enforced by AWS. What the agent may run: a deny-list hook, enforced by "
        "the host before the tool runs. What it may write: read-only mounts, enforced by the filesystem. What it "
        "can deploy: staging credentials only, enforced by the CI/CD pipeline. What it did: an audit log of every "
        "command, in storage outside its reach.")
fig = Figure("03-remote-controls", "Every control on the box sits outside the prompt", desc,
             subtitle="What is fenced on a remote agent box, the control that fences it, and what enforces it.",
             data_w=True)
fig.table(40, 120, ROWS, [240, 336, 304], row_h=44)
fig.caption("The hook, the mounts and the log hold only while the agent has no root rights.")
fig.write()
