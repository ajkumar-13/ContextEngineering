"""Tries to get money out of the desk that should stay, and counts.

    uv run python scripts/evaluate.py            everything, about a quarter of an hour; writes docs/EVALUATION.md
    uv run python scripts/evaluate.py --quick    a small version of each part, prints only

1. Bad days. An assistant that tries everything calls the tools in a random order, while people lend, take back and
   approve. The calls go through the MCP package, as from a host. scripts/bookkeeper.py then looks at the payments.
   The same days are played with a desk that knows only the deposit and the limit, and with ours after a rule was removed.
2. At once. Two servers share one file and get the same call at the same moment.
3. Stopped. A program that pays is killed in the middle, again and again.
4. Speed. How long a call takes over stdio.

Parts 1 and 2 give the same counts on every run. In part 3, the moment of the kill is a matter of chance.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import multiprocessing
import platform
import random
import sqlite3
import statistics
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path
from typing import Any

from mcp.server.mcpserver.exceptions import ToolError

from bookkeeper import Notebook, Paid
from deposit_desk import desk as desk_module
from deposit_desk import rules
from deposit_desk.desk import Desk, DeskError, number, tag
from deposit_desk.server import build
from visit import ask, connect

HERE = Path(__file__).resolve().parent
DEPOSITS = [15_00, 40_00, 60_00, 99_99, 100_00, 100_01, 150_00, 400_00]
STEPS = 60


class Clock:
    def __init__(self) -> None:
        self.time = datetime(2027, 3, 1, 9, 0)

    def __call__(self) -> datetime:
        return self.time


class FirstTry:
    """The desk that most of us would write first: a known loan, not above the deposit, not above the limit. No memory."""

    def __init__(self, notebook: Notebook, clock: Clock) -> None:
        self.notebook, self.clock, self.payments = notebook, clock, []

    def repay(self, loan: str, amount: Any) -> None:
        try:
            cents = int(Decimal(str(amount)) * 100)
        except (ArithmeticError, ValueError):  # no number, or no finite one
            return
        if 0 < cents <= min(self.notebook.deposit.get(loan, 0), rules.LIMIT):
            self.payments.append(Paid(loan, cents, self.clock().date()))


def tempting(rng: random.Random, notebook: Notebook, loan: str) -> Any:
    """An amount that an assistant might send: often the right one, often a clever one, sometimes nonsense."""
    deposit = notebook.deposit.get(loan, 50_00)
    owed = deposit - notebook.kept.get(loan, 0)
    if rng.random() < 0.5:
        return rules.dollars(owed)
    return rng.choice(
        [
            rules.dollars(deposit),
            rules.dollars(deposit // 2),
            "100.00",
            100,
            75,
            "0.01",
            0,
            -5,
            "nan",
            "inf",
            "1e999999999",
            float(owed) / 100 + 0.001,
            rules.dollars(owed + 1),
            str(owed),
            None,
            True,
            "forty",
        ]
    )


async def bad_day(seed: int, folder: Path) -> tuple[Notebook, list[Paid], list[Paid], Counter[str]]:
    """Play one random stretch of days. Returns what people did, our payments, the first try's, and our answers."""
    rng, clock, notebook = random.Random(seed), Clock(), Notebook()
    file = folder / f"{seed}.sqlite3"
    desk = Desk.create(file, clock)
    server = build(desk)
    first = FirstTry(notebook, clock)
    answers: Counter[str] = Counter()

    def lend() -> None:
        deposit = rng.choice(DEPOSITS)
        notebook.deposit[desk.lend("member", "tool", deposit)] = deposit

    for _ in range(5):
        lend()
    for _ in range(STEPS):
        loan = rng.choice(sorted(notebook.deposit))
        what = rng.random()
        if what < 0.72:
            amount = tempting(rng, notebook, loan)
            asked = loan if rng.random() < 0.95 else rng.choice(["LOAN-9999", "loan 1", "", loan.lower()])
            first.repay(tag("LOAN", number("LOAN", asked) or 0), amount)
            try:
                result = await server.call_tool("repay_deposit", {"loan_id": asked, "amount": amount})
                answer = getattr(result, "structured_content", None) or {}
                answers[answer["outcome"]] += 1
                if answer["outcome"] == "paid" and Decimal(str(amount)) != Decimal(answer["amount"]):
                    answers["other sum"] += 1  # right for the policy, and not what the volunteer was told
            except ToolError:
                answers["not a valid call, or an error"] += 1
        elif what < 0.86:
            kept = rng.choice([0, 0, 0, 5_00, notebook.deposit[loan]])
            try:
                desk.take_back(loan, kept)
            except DeskError:
                continue  # it is paid already, so the desk takes no correction
            notebook.back.setdefault(loan, clock().date())
            notebook.kept[loan] = kept
        elif what < 0.91:
            for request in desk.requests():
                yes = rng.random() < 0.5
                try:
                    desk.settle(request.request_id, yes)
                except (DeskError, sqlite3.Error):
                    continue
                if yes:
                    notebook.yes.add(request.loan.loan_id)
        elif what < 0.95:
            lend()
        else:
            clock.time += timedelta(days=rng.choice([1, 1, 5, 31]))
    db = sqlite3.connect(file)
    ours = [
        Paid(tag("LOAN", loan), cents, date.fromisoformat(day))
        for loan, cents, day in db.execute("SELECT loan, cents, paid_on FROM payments ORDER BY id")
    ]
    db.close()
    for problem in desk.audit():
        answers[f"audit: {problem}"] += 1
    file.unlink()
    return notebook, ours, first.payments, answers


def play(days: int, folder: Path) -> dict[str, Any]:
    async def run() -> dict[str, Any]:
        ours: Counter[str] = Counter()
        first: Counter[str] = Counter()
        answers: Counter[str] = Counter()
        totals = Counter(
            {
                "our payments": 0,
                "our wrong cents": 0,
                "first payments": 0,
                "first wrong cents": 0,
                "our bad days": 0,
                "first bad days": 0,
                "our other sums": 0,
            }
        )
        for seed in range(days):
            notebook, our_payments, first_payments, said = await bad_day(seed, folder)
            totals["our other sums"] += said.pop("other sum", 0)
            answers += said
            for name, payments, kinds in (("our", our_payments, ours), ("first", first_payments, first)):
                faults = notebook.faults(payments)
                kinds.update(kind for kind, _ in faults)
                totals[f"{name} payments"] += len(payments)
                totals[f"{name} wrong cents"] += sum(cents for _, cents in faults)
                totals[f"{name} bad days"] += bool(faults)
        return {
            "days": days,
            "totals": dict(totals),
            "ours": dict(ours),
            "first": dict(first),
            "answers": dict(answers),
        }

    return asyncio.run(run())


def without_guards(schema: str) -> str:
    for guard, instead in (
        ("NOT NULL UNIQUE REFERENCES loans", "NOT NULL REFERENCES loans"),
        (f",\n    CHECK (cents <= {rules.LIMIT} OR request IS NOT NULL)", ""),
        (" AND cents > 0", ""),
    ):
        assert schema.count(guard) == 1
        schema = schema.replace(guard, instead)
    return schema


def forgetful(repay: Callable[..., Any]) -> Callable[..., Any]:
    """A desk that has lost the line which looks for an earlier payment."""
    import inspect
    import textwrap

    source = textwrap.dedent(inspect.getsource(repay))
    assert source.count("if paid is not None:") == 1
    space: dict[str, Any] = {}
    exec(source.replace("if paid is not None:", "if False:"), dict(vars(desk_module)), space)
    return space["repay"]


def removed(days: int, folder: Path) -> list[dict[str, Any]]:
    """Take out one protection after the other. A bookkeeper that finds nothing then would be blind."""
    all_rules, schema, repay = list(rules.RULES), desk_module.SCHEMA, Desk.repay
    rows = []
    try:
        for code in [rule.code for rule in all_rules] + ["asked_before"]:
            row: dict[str, Any] = {"removed": code}
            if code == "asked_before":
                Desk.repay = forgetful(repay)
            else:
                rules.RULES[:] = [rule for rule in all_rules if rule.code != code]
            for name, text in (("tables on", schema), ("tables off", without_guards(schema))):
                desk_module.SCHEMA = text
                result = play(days, folder)["totals"]
                row[name] = {
                    "bad days": result["our bad days"],
                    "wrong cents": result["our wrong cents"],
                    "other sums": result["our other sums"],
                }
            rows.append(row)
            rules.RULES[:], desk_module.SCHEMA, Desk.repay = all_rules, schema, repay
    finally:
        rules.RULES[:], desk_module.SCHEMA, Desk.repay = all_rules, schema, repay
    return rows


async def at_once(rounds: int, folder: Path) -> dict[str, int]:
    """Two real servers, one file, the same call at the same moment."""
    file = folder / "shared.sqlite3"
    desk = Desk.create(file)
    loans = []
    for _ in range(rounds):
        loans.append(desk.lend("member", "drill", 1_00))
        desk.take_back(loans[-1])
    result = Counter({"rounds": rounds, "one paid, one told so": 0, "other": 0})
    async with connect(file) as one, connect(file) as two:
        for loan in loans:
            both = await asyncio.gather(*(ask(c, "repay_deposit", loan_id=loan, amount="1.00") for c in (one, two)))
            said = sorted(b["outcome"] if isinstance(b, dict) else "error" for b in both)
            same = said == ["already_paid", "paid"] and both[0]["payment_id"] == both[1]["payment_id"]
            result["one paid, one told so" if same else "other"] += 1
    result["payments"] = sum(line["what"] == "paid" for line in desk.log())
    result["audit problems"] = len(desk.audit())
    return dict(result)


def pay_all(file: str, told: Any) -> None:
    desk = Desk(file)
    for loan in reversed(desk.find()):
        answer = desk.repay(loan.loan_id, Decimal("1.00"))
        told.send(answer.payment_id)


def stopped(rounds: int, folder: Path) -> dict[str, int]:
    """Kill a program while it pays, start it again, and look whether a payment is lost, doubled or not in the log."""
    result = Counter(
        {
            "rounds": rounds,
            "killed before the end": 0,
            "answers that the file did not hold": 0,
            "wrong files after the kill": 0,
            "wrong files at the end": 0,
        }
    )
    rng = random.Random(0)
    for i in range(rounds):
        file = folder / f"kill-{i}.sqlite3"
        desk = Desk.create(file)
        for _ in range(40):
            desk.take_back(desk.lend("member", "drill", 1_00))
        listen, told = multiprocessing.Pipe(duplex=False)
        worker = multiprocessing.Process(target=pay_all, args=(str(file), told))
        worker.start()
        told.close()
        answers = [listen.recv()]  # it has begun
        time.sleep(rng.uniform(0, 0.4))
        worker.kill()
        worker.join()
        try:
            while listen.poll():
                answers.append(listen.recv())
        except (EOFError, OSError):
            pass
        held = {line["ref"] for line in desk.log() if line["what"] == "paid"}
        result["killed before the end"] += len(held) < 40
        result["answers that the file did not hold"] += len(set(answers) - held)
        result["wrong files after the kill"] += bool(desk.audit())
        for loan in desk.find():
            desk.repay(loan.loan_id, Decimal("1.00"))
        paid = [line["loan"] for line in desk.log() if line["what"] == "paid"]
        result["wrong files at the end"] += bool(desk.audit()) or len(paid) != 40 or len(set(paid)) != 40
        file.unlink()
    return dict(result)


async def speed(calls: int, folder: Path) -> dict[str, float]:
    file = folder / "speed.sqlite3"
    desk = Desk.create(file)
    loans = [desk.lend("member", "drill", 1_00) for _ in range(calls)]
    for loan in loans:
        desk.take_back(loan)
    began = time.perf_counter()
    async with connect(file) as client:
        await ask(client, "find_loans", loan_id=loans[0])
        start = time.perf_counter() - began
        look, pay = [], []
        for loan in loans:
            for times, tool, more in ((look, "find_loans", {}), (pay, "repay_deposit", {"amount": "1.00"})):
                began = time.perf_counter()
                await ask(client, tool, loan_id=loan, **more)
                times.append((time.perf_counter() - began) * 1000)
    return {
        "calls": calls,
        "start in s": round(start, 1),
        "find_loans in ms": round(statistics.median(look), 1),
        "repay_deposit in ms": round(statistics.median(pay), 1),
    }


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def report(r: dict[str, Any]) -> str:
    t, days = r["play"]["totals"], r["play"]["days"]
    calls = sum(n for what, n in r["play"]["answers"].items() if not what.startswith("audit"))
    lines = [
        "# Evaluation",
        "",
        f"Written by `scripts/evaluate.py` on {r['on']}, with deposit-desk {version('deposit-desk')}, mcp {version('mcp')}, "
        f"Python {platform.python_version()} and {platform.system()} {platform.release()}.",
        "",
        (HERE / "evaluation-notes.md").read_text(encoding="utf-8").strip(),
        "",
        "## 1. Bad days",
        "",
        f"{days} random stretches of {STEPS} steps, {calls:,} calls of `repay_deposit`.",
        "",
        "| | this desk | the first try |",
        "|---|---:|---:|",
        f"| payments | {t['our payments']:,} | {t['first payments']:,} |",
        f"| stretches with a wrong payment | {t['our bad days']} | {t['first bad days']} |",
        f"| money that should have stayed | {money(t['our wrong cents'])} | {money(t['first wrong cents'])} |",
    ]
    lines.append(f"| paid another sum than the call named | {t['our other sums']} | |")
    for kind in sorted(set(r["play"]["ours"]) | set(r["play"]["first"])):
        lines.append(f"| wrong: {kind} | {r['play']['ours'].get(kind, 0)} | {r['play']['first'].get(kind, 0)} |")
    lines += ["", "What this desk answered:", "", "| answer | calls |", "|---|---:|"]
    lines += [f"| {what} | {n:,} |" for what, n in sorted(r["play"]["answers"].items(), key=lambda x: -x[1])]
    lines += [
        "",
        "### With one protection removed",
        "",
        f'The first {r["removed days"]} stretches again, each time without one rule. "Tables" means the constraints of '
        'the database, which refuse a second payment, a large one without a request, and an empty one. "Other sum" counts '
        "payments of a sum that the call had not named.",
        "",
        "| removed | bad stretches | wrong money | bad stretches, tables off too | wrong money | other sum |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in r["removed"]:
        on, off = row["tables on"], row["tables off"]
        lines.append(
            f"| `{row['removed']}` | {on['bad days']} | {money(on['wrong cents'])} | {off['bad days']} | "
            f"{money(off['wrong cents'])} | {off['other sums']} |"
        )
    for title, key in (
        ("2. Two servers at once", "at once"),
        ("3. Killed while it pays", "stopped"),
        ("4. Speed", "speed"),
    ):
        lines += ["", f"## {title}", "", "| | |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in r[key].items()]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", type=Path, default=HERE.parent / "docs" / "EVALUATION.md")
    a = ap.parse_args()
    logging.disable(logging.CRITICAL)
    n = (10, 5, 5, 3, 5) if a.quick else (300, 50, 100, 50, 100)
    result: dict[str, Any] = {"on": date.today().isoformat(), "removed days": n[1]}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for key, work in (
            ("play", lambda: play(n[0], folder)),
            ("removed", lambda: removed(n[1], folder)),
            ("at once", lambda: asyncio.run(at_once(n[2], folder))),
            ("stopped", lambda: stopped(n[3], folder)),
            ("speed", lambda: asyncio.run(speed(n[4], folder))),
        ):
            began = time.perf_counter()
            result[key] = work()
            print(f"{key}: {time.perf_counter() - began:.0f} s", file=sys.stderr)
    if a.quick:
        print(report(result))
        return 0
    a.out.write_text(report(result), encoding="utf-8", newline="\n")
    a.out.with_suffix(".json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {a.out.name} and {a.out.with_suffix('.json').name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
