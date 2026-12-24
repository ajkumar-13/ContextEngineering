"""Project deposit-desk, architecture: who calls whom. Writes docs/diagrams/architecture.svg."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve()
KIT = next(p / "series-standard" / "tools" for p in HERE.parents if (p / "series-standard" / "tools" / "figkit.py").exists())
sys.path.insert(0, str(KIT))
from figkit import Box, Figure  # noqa: E402

fig = Figure(
    "architecture", "Two ways in, one desk",
    "The host starts the server over stdio. The server module passes each call to the desk module. The people's commands in the "
    "module cli use the same desk. The desk asks the module rules for a decision, and reads and writes one SQLite file.",
    subtitle="Only the desk touches the file, and only the rules decide.", data_w=True)
host, server = Box(40, 128, 184, 104), Box(288, 128, 184, 104)
person, cli = Box(40, 320, 184, 104), Box(288, 320, 184, 104)
desk, rules, file = Box(544, 224, 160, 104), Box(752, 128, 168, 104), Box(752, 320, 168, 104)
fig.card(host.x, host.y, host.w, host.h, heading="The host", lines=["an MCP program", "with a model"], style="note", color="blue")
fig.card(server.x, server.y, server.w, server.h, heading="server", lines=["tools, resource,", "prompt"], style="note", color="blue")
fig.card(person.x, person.y, person.w, person.h, heading="A person", lines=["at a terminal"], style="note", color="purple")
fig.card(cli.x, cli.y, cli.w, cli.h, heading="cli", lines=["lend, returned,", "treasurer, log"], style="note", color="purple")
fig.card(desk.x, desk.y, desk.w, desk.h, heading="desk", lines=["one transaction", "for each call"], style="note")
fig.card(rules.x, rules.y, rules.w, rules.h, heading="rules", lines=["six sentences,", "six checks"], style="note")
fig.card(file.x, file.y, file.w, file.h, heading="SQLite file", lines=["loans, requests,", "payments, log"], style="note", color="orange")
fig.arrow((host.right, host.cy), (server.x, server.cy), label="stdio")
fig.arrow((person.right, person.cy), (cli.x, cli.cy))
fig.arrow((server.right, 180), (desk.x + 40, desk.y), via=((desk.x + 40, 180),))
fig.arrow((cli.right, 372), (desk.x + 40, desk.bottom), via=((desk.x + 40, 372),))
fig.arrow((desk.x + 128, desk.y), (rules.x, 180), via=((desk.x + 128, 180),))
fig.arrow((desk.x + 128, desk.bottom), (file.x, 372), via=((desk.x + 128, 372),))
fig.caption("The server knows no rule and keeps nothing between two calls.")
fig.write()
