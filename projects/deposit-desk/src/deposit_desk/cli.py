"""The command line: what people do. Lending, taking back and releasing large payments happen here, never over MCP."""

from __future__ import annotations

import argparse
import io
import re
import sqlite3
import sys
from collections.abc import Sequence
from datetime import date

from .desk import Desk, DeskError
from .example import fill
from .rules import policy_text


def cents(text: str) -> int:
    if not re.fullmatch(r"[0-9]{1,6}(\.[0-9]{2})?", text):
        raise argparse.ArgumentTypeError(f"{text!r} is no amount. Write dollars such as 40 or 37.50.")
    whole, _, rest = text.partition(".")
    return int(whole) * 100 + int(rest or 0)


def day(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is no date. Write it as 2026-12-24.") from None


def plain(text: object) -> str:
    """Text for a terminal. A note from the model could hold control characters that move the cursor or hide words."""
    return "".join(c if c.isprintable() else f"<{ord(c):x}>" for c in str(text))


def show(desk: Desk) -> int:
    print("Loans")
    for loan in reversed(desk.find()):
        print(f"  {loan.loan_id}  {plain(loan.member):22} {plain(loan.tool):20} open {loan.open:>7}  {loan.state}")
    for status in ("waiting", "refused"):
        for r in desk.requests(status):
            print(
                f"{'Waiting for' if status == 'waiting' else 'Refused by'} the treasurer: {r.request_id}  "
                f"{r.loan.loan_id}  {r.amount}  {r.why}"
            )
    for ref, written, queue, text in desk.notes():
        print(f"{ref} ({written}, {queue}), written by the assistant: {plain(text)}")
    return 0


def treasurer(desk: Desk, again: bool) -> int:
    """One question for each request. Every line that the treasurer reads comes from the records, none from the model."""
    if not sys.stdin.isatty():
        print("A person has to answer here, so this command needs a terminal window.", file=sys.stderr)
        return 2
    waiting = desk.requests() + (desk.requests("refused") if again else [])
    for i, r in enumerate(waiting, start=1):
        loan = r.loan
        print(f"[{i} of {len(waiting)}] {r.request_id}: pay {r.amount} dollars to {plain(loan.member)}?")
        print(f"  {loan.loan_id}, {plain(loan.tool)}, lent {loan.lent_on}, back {loan.returned_on}")
        print(f"  deposit {loan.deposit}, kept back {loan.kept_back}")
        print(f"  {r.why}")
        try:
            reply = input("Type yes to pay, no to refuse, or press Enter to decide later: ").strip().lower()
        except (EOFError, KeyboardInterrupt):  # Ctrl+C, or the end of the input; an answer given before stays
            print("\nStopped. This request and those after it are left as they are.")
            return 2
        if reply not in ("yes", "no"):
            print("  Left as it is.")
            continue
        try:
            answer = desk.settle(r.request_id, reply == "yes")
        except DeskError as error:
            print(f"  {error}")
            continue
        print(f"  {'Paid, ' + str(answer.payment_id) if answer.outcome == 'paid' else 'Refused'}.")
    if not waiting:
        print("Nothing is waiting.")
    return 0


def log(desk: Desk) -> int:
    for r in desk.log():
        amount = "" if r["cents"] is None else f"{int(r['cents']) / 100:.2f}"
        parts = [r["loan"], amount, r["ref"], r["why"]]
        print(f"{r['id']:>4}  {r['at']}  {r['who']:<9}  {r['what']}  " + "  ".join(plain(p) for p in parts if p))
    problems = desk.audit()
    print("\n".join(problems) if problems else "The log and the payments tell the same story.")
    return 1 if problems else 0


def serve(desk: Desk) -> int:
    from .server import build  # the MCP package is slow to load, and only this command needs it

    build(desk).run()  # stdio: one host, no port
    return 0


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="deposit-desk", description="Pays back the deposits of a tool library.")
    ap.add_argument("--db", default="desk.sqlite3", help="the desk's file (default: desk.sqlite3 in this folder)")
    sub = ap.add_subparsers(dest="command", required=True, metavar="COMMAND")
    p = sub.add_parser("init", help="make a new file with invented loans")
    p.add_argument("--empty", action="store_true", help="without the invented loans")
    p = sub.add_parser("lend", help="record that a tool goes out")
    p.add_argument("member")
    p.add_argument("tool")
    p.add_argument("deposit", type=cents)
    p = sub.add_parser("returned", help="record that a tool is back")
    p.add_argument("loan_id")
    p.add_argument("--keep", type=cents, help="dollars kept back for a repair or a missing part; 0 takes that back")
    p.add_argument("--on", type=day, help="the day on which it came back (default: today)")
    p = sub.add_parser("not-returned", help="take back a return that was entered for the wrong loan")
    p.add_argument("loan_id")
    sub.add_parser("show", help="list the loans, what waits for the treasurer, and the notes")
    p = sub.add_parser("treasurer", help="answer the requests for large or late payments")
    p.add_argument("--again", action="store_true", help="ask about refused requests as well")
    sub.add_parser("log", help="print the log and compare it with the payments")
    sub.add_parser("policy", help="print the rules")
    sub.add_parser("serve", help="run the MCP server over stdio; a host starts this")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # Windows writes an old character set into a file or a pipe
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")
    try:
        if args.command == "policy":
            print(policy_text(), end="")
            return 0
        if args.command == "init":
            desk = Desk.create(args.db) if args.empty else Desk.create(args.db, fill=fill)
            print(f"Made {desk.path.resolve()}")
            return 0
        desk = Desk(args.db)
        match args.command:
            case "lend":
                print(f"{desk.lend(args.member, args.tool, args.deposit)} is lent.")
                return 0
            case "returned":
                loan = desk.take_back(args.loan_id, args.keep, args.on)
                print(f"{loan.loan_id}, {plain(loan.tool)}, lent to {plain(loan.member)}: back since {loan.returned_on}.")
                print(f"Kept back: {loan.kept_back} dollars. Open: {loan.open} dollars.")
                return 0
            case "not-returned":
                loan = desk.undo_return(args.loan_id)
                print(f"{loan.loan_id}, {plain(loan.tool)}, lent to {plain(loan.member)}: out again.")
                return 0
            case "show":
                return show(desk)
            case "treasurer":
                return treasurer(desk, args.again)
            case "log":
                return log(desk)
            case _:
                return serve(desk)
    except DeskError as error:
        print(error, file=sys.stderr)
        return 2
    except sqlite3.Error as error:
        print(f"The desk cannot use its file: {error}.", file=sys.stderr)
        return 2
