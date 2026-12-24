"""Post 29 hero: the tool-library server, its five capabilities, where each lands in the window, and the one rule in code.

Run from the series root:  uv run python posts/29-build-mcp-server/diagrams/src/00-hero-build-mcp-server.py
Writes posts/29-build-mcp-server/diagrams/00-hero-build-mcp-server.svg.
Every name is read from the companion snippets/project/mcp-server-full/server.py and asserted; the limit (100 dollars)
is its REPAY_LIMIT and the line count its len(splitlines()). Where each primitive enters the window (tools in
02, a resource in 04 when the host attaches it, a prompt in 06 when the user picks it) is post 15's table, which
the body repeats; the transport is the companion's default, mcp.run() over stdio. Layer bands take their lifetime
role colour, and each server row takes the colour of the layer its text reaches.
"""
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Figure, Box  # noqa: E402

POST = Path(__file__).resolve().parents[2]
BODY = (POST / "index.md").read_text(encoding="utf-8")
BODY = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", BODY)  # compare with link markup removed
SERVER = (POST / "snippets" / "project" / "mcp-server-full" / "server.py").read_text(encoding="utf-8")
SERVER = SERVER.replace("\r\n", "\n")

TOOLS = re.findall(r"@mcp\.tool\([\s\S]*?\)\n(?:@\w+[^\n]*\n)*def (\w+)\(", SERVER)
RESOURCE = re.search(r'@mcp\.resource\("([^"]+)"\)', SERVER).group(1)
PROMPT = re.search(r'@mcp\.prompt\("([^"]+)"\)', SERVER).group(1)
LIMIT = int(re.search(r"^REPAY_LIMIT = (\d+)", SERVER, re.M).group(1))
LINES = len(SERVER.splitlines())
assert TOOLS == ["search_loans", "repay_deposit", "escalate_to_human"], TOOLS
assert RESOURCE == "file://deposit_policy.md" and PROMPT == "triage_intake"
assert LIMIT == 100 and LINES == 135
assert "if amount > REPAY_LIMIT:" in SERVER and re.search(r"^    mcp\.run\(\)", SERVER, re.M)
for phrase in ("`server.py` has 135 lines", "over 100 dollars, the tool pays nothing",
               "Nothing in the protocol sends it a file from the repository", "**With stdio**",
               "file://deposit_policy.md layer 04 when the host attaches it"):
    assert phrase in BODY, phrase

LAYERS = ["System prompt", "Tools and MCP descriptions", "Memory and state", "Retrieved chunks",
          "Conversation history", "User instruction"]
ROLE = {1: "stable", 2: "stable", 3: "turn", 4: "turn", 5: "history", 6: "user"}

desc = ("Left, a host application holds the model's window as six layer bands, 01 System prompt to 06 User "
        "instruction, and an MCP client. The client starts the tool-library server over stdio. The server, "
        "server.py of 135 lines, exposes three tools, search_loans (read), repay_deposit (write) and "
        "escalate_to_human (workflow), whose schemas reach 02 Tools and MCP descriptions; the resource "
        "file://deposit_policy.md, which reaches 04 Retrieved chunks when the host attaches it; and the prompt "
        "triage_intake, which reaches 06 User instruction when the user picks it. Inside repay_deposit a gate "
        "checks amount against REPAY_LIMIT, 100 dollars, in code. AGENTS.md sits below the server: read by "
        "people and coding agents, not sent by the protocol.")
fig = Figure("00-hero-build-mcp-server", "Five things reach the model; one limit is code", desc,
             subtitle="The tool-library server over stdio. Every name is read from its server.py.",
             height=720, data_w=True)

# the host and the window inside it
host = Box(40, 112, 400, 520)
fig.fill(host, "neutral-soft", radius=8, fit=False)
fig.outline(host, "border", radius=8)
fig.text(host.x + 16, host.y + 32, "Host application", "head")
fig.text(host.x + 16, host.y + 56, "for example Claude Desktop or Claude Code", "note")

SX, SW, Y0, BH, GAP = 56, 216, 216, 40, 8
fig.text(SX, Y0 - 12, "The model's window", "label")
tops = {k: Y0 + (k - 1) * (BH + GAP) for k in range(1, 7)}
for k, name in enumerate(LAYERS, start=1):
    band = Box(SX, tops[k], SW, BH)
    fig.fill(band, f"{ROLE[k]}-soft", radius=4, fit=False)
    fig.outline(band, f"{ROLE[k]}-line", radius=4)
    fig.text(SX + 12, tops[k] + 26, f"{k:02d} {name}", "label")

client = Box(344, tops[1], 80, tops[6] + BH - tops[1])
fig.fill(client, "surface", radius=8, fit=False)
fig.outline(client, "rule", radius=8)
fig.text(client.cx, client.y + 28, "MCP", "head", anchor="middle")
fig.text(client.cx, client.y + 48, "client", "head", anchor="middle")
for k, role, label in ((2, "stable", "tools"), (4, "turn", "resource"), (6, "user", "prompt")):
    y = tops[k] + BH // 2
    fig.arrow((client.x, y), (SX + SW + 2, y), color=role)
    fig.text(client.x - 8, y - 8, label, "note", anchor="end")
fig.text(host.x + 16, 560, "starts server.py as a subprocess", "note")
fig.text(host.x + 16, 584, "should ask before a tool runs", "note")

# the server
SV = Box(520, 112, 400, 408)
fig.fill(SV, "neutral-soft", radius=8, fit=False)
fig.outline(SV, "border", radius=8)
fig.text(SV.x + 16, SV.y + 32, "Server: tool-library", "head")
fig.text(SV.x + 16, SV.y + 56, f"server.py, {LINES} lines", "note")

ROWS = [("tool", TOOLS[0], "read", "stable"), ("tool", TOOLS[1], "write", "stable"),
        ("tool", TOOLS[2], "workflow", "stable"), ("resource", RESOURCE, "", "turn"), ("prompt", PROMPT, "", "user")]
ys = [184, 232, 360, 408, 456]
for (kind, ident, note, role), y in zip(ROWS, ys):
    r = Box(SV.x + 16, y, SV.w - 32, 40)
    fig.fill(r, f"{role}-soft", radius=4, fit=False)
    fig.outline(r, f"{role}-line", radius=4)
    fig.text(r.x + 12, y + 26, kind, "note")
    fig.text(r.x + 96, y + 26, ident, "code")
    if note:
        fig.text(r.right - 12, y + 26, note, "note", anchor="end")

gate = Box(SV.x + 96, 280, SV.w - 112, 64)
fig.fill(gate, "surface", radius=4, fit=False)
fig.outline(gate, "ink", width=2.5, radius=4)
fig.text(gate.x + 12, gate.y + 26, "if amount > REPAY_LIMIT:", "code")
fig.text(gate.x + 12, gate.y + 50, f"limit {LIMIT} dollars, checked in code", "label")
fig.text(SV.x + 16, gate.y + 38, "the gate", "note")

fig.arrow((client.right, 300), (SV.x - 2, 300), label="stdio")

agents = Box(520, 536, 400, 96)
fig.fill(agents, "surface", radius=8, fit=False)
fig.outline(agents, "rule", width=1, dash="lead", radius=8)
fig.text(agents.x + 16, agents.y + 32, "AGENTS.md", "code")
fig.text(agents.x + 16, agents.y + 60, "read by people and coding agents,", "note")
fig.text(agents.x + 16, agents.y + 80, "not sent by the protocol", "note")

fig.caption("Tools are the model's to call, the resource the host's to attach, the prompt the user's to pick.")
fig.write()
