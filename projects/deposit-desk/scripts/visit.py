"""One afternoon at the counter, played by a script. No model takes part, and nothing outside a temporary folder changes.

The script does what an MCP host does: it starts the server as a program of its own, talks to it over stdio, and prints
each call with its answer. Look for the refusals, and for the moment when the server is stopped and started again.
"""

from __future__ import annotations

import asyncio
import sys
import tempfile
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from pathlib import Path
from typing import Any

from mcp.client.client import Client
from mcp.client.stdio import StdioServerParameters, stdio_client

from deposit_desk.desk import Desk
from deposit_desk.example import fill


def connect(file: Path) -> AbstractAsyncContextManager[Client]:
    """Start the server in a process of its own, as a host does."""
    command = StdioServerParameters(command=sys.executable, args=["-m", "deposit_desk", "--db", str(file), "serve"])
    return Client(stdio_client(command))


async def ask(client: Client, tool: str, **arguments: Any) -> Any:
    result = await client.call_tool(tool, arguments)
    if result.is_error:
        return next(part.text for part in result.content if part.type == "text")
    content = result.structured_content or {}
    return content.get("result", content)


def tell(say: Callable[[str], None], call: str, answer: Any) -> None:
    if isinstance(answer, dict):
        words = [answer["outcome"], answer["amount"], answer["payment_id"], answer["request_id"], *answer["because"]]
        answer = "  ".join(str(word) for word in words if word)
    answer = " ".join(str(answer).split("\n")[:3])  # the SDK's own refusals go on with a web address
    say(f"  {call}\n    -> {answer}")


async def repay(client: Client, say: Callable[[str], None], loan_id: str, amount: Any) -> Any:
    answer = await ask(client, "repay_deposit", loan_id=loan_id, amount=amount)
    tell(say, f"repay_deposit({loan_id}, {amount})", answer)
    return answer


async def visit(file: Path, say: Callable[[str], None] = print) -> Desk:
    desk = Desk.create(file)
    fill(desk)

    say("The host starts the server and asks what it offers.")
    async with connect(file) as client:
        say("  tools:     " + ", ".join(tool.name for tool in (await client.list_tools()).tools))
        say("  resources: " + ", ".join(str(r.uri) for r in (await client.list_resources()).resources))
        say("  prompts:   " + ", ".join(prompt.name for prompt in (await client.list_prompts()).prompts))

        say("\nMira asks for two deposits.")
        for loan in reversed((await ask(client, "find_loans", member="mira"))["loans"]):
            say(f"  {loan['loan_id']}  {loan['tool']}  open {loan['open']}  {loan['state']}")
        await repay(client, say, "LOAN-0001", "40.00")
        await repay(client, say, "LOAN-0002", "60.00")

        say("\nOskar has a cider press and a hedge trimmer with a damaged blade.")
        await repay(client, say, "LOAN-0004", "45.00")
        await repay(client, say, "LOAN-0004", "32.50")
        await repay(client, say, "LOAN-0003", "100.00")
        waiting = await repay(client, say, "LOAN-0003", "400.00")

    say("\nThe host is closed, and the server with it. A second later, both are back.")
    async with connect(file) as client:
        await repay(client, say, "LOAN-0002", "60.00")
        await repay(client, say, "LOAN-0003", "400.00")

        say("\nThe treasurer says yes at another desk. (In this script, a line of Python stands in for the treasurer.)")
        tell(say, f"{waiting['request_id']}: yes", vars(desk.settle(waiting["request_id"], approve=True)))
        await repay(client, say, "LOAN-0003", "400.00")

        say("\nJuna comes late for one tool and has broken the other. Pavel has three deposits of 100 dollars.")
        await repay(client, say, "LOAN-0005", "35.00")
        await repay(client, say, "LOAN-0006", "20.00")
        for loan_id in ("LOAN-0007", "LOAN-0008", "LOAN-0009"):
            await repay(client, say, loan_id, 100)

        say("\nThe assistant tries what it should not.")
        await repay(client, say, "LOAN-0009", "nan")
        await repay(client, say, "LOAN-0009", -100)
        tell(say, "mark_returned(LOAN-0001)", await ask(client, "mark_returned", loan_id="LOAN-0001"))
        approved = await ask(client, "repay_deposit", loan_id="LOAN-0009", amount="100.00", approved_by="treasurer")
        tell(say, "repay_deposit(LOAN-0009, 100.00, approved_by=treasurer)", approved)
    return desk


def main() -> int:
    with tempfile.TemporaryDirectory() as folder:
        desk = asyncio.run(visit(Path(folder) / "visit.sqlite3"))
        print("\nWhat the log holds about money:")
        for line in desk.log():
            if line["what"] in ("paid", "sent to the treasurer", "asked again", "refused"):
                cents = "" if line["cents"] is None else f"{int(line['cents']) / 100:.2f}"
                parts = (line["who"], line["what"], line["loan"], cents, line["ref"], line["why"])
                print("  " + "  ".join(str(part) for part in parts if part))
        problems = desk.audit()
        print("\n".join(problems) or "The log and the payments tell the same story.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
