"""The desk: loans, payments, requests for the treasurer, notes and the log, in one SQLite file.

Every change happens in one transaction: look at the records, decide, write the result and the line in the log.
Either all of it is in the file or none of it, and two programs that share the file take turns.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal

from .rules import LIMIT, Facts, decide, dollars

VERSION = 1  # of the file format
NOTES_A_DAY = 20
WAIT = 10  # seconds that a program waits for its turn at the file

# The tables hold a second line of defence. If a rule in Python were lost, the file itself would still refuse a second
# payment for a loan, and a payment above the limit that the treasurer has not approved.
SCHEMA = f"""
CREATE TABLE loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member TEXT NOT NULL,
    tool TEXT NOT NULL,
    deposit INTEGER NOT NULL CHECK (typeof(deposit) = 'integer' AND deposit > 0),
    lent_on TEXT NOT NULL,
    returned_on TEXT,
    kept INTEGER NOT NULL DEFAULT 0 CHECK (typeof(kept) = 'integer' AND kept BETWEEN 0 AND deposit)
);
CREATE TABLE requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    loan INTEGER NOT NULL REFERENCES loans (id),
    cents INTEGER NOT NULL,
    why TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'approved', 'refused', 'void'))
);
CREATE UNIQUE INDEX one_open_request ON requests (loan) WHERE status IN ('waiting', 'approved');
CREATE TABLE payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    loan INTEGER NOT NULL UNIQUE REFERENCES loans (id),
    cents INTEGER NOT NULL CHECK (typeof(cents) = 'integer' AND cents > 0),
    paid_on TEXT NOT NULL,
    request INTEGER UNIQUE REFERENCES requests (id),
    CHECK (cents <= {LIMIT} OR request IS NOT NULL)
);
CREATE TABLE notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    written_on TEXT NOT NULL,
    queue TEXT NOT NULL,
    text TEXT NOT NULL
);
CREATE TABLE log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    who TEXT NOT NULL,
    what TEXT NOT NULL,
    loan TEXT,
    cents INTEGER,
    ref TEXT,
    why TEXT
);
CREATE TRIGGER payments_stay BEFORE UPDATE ON payments BEGIN SELECT RAISE(ABORT, 'a payment is never changed'); END;
CREATE TRIGGER payments_last BEFORE DELETE ON payments BEGIN SELECT RAISE(ABORT, 'a payment is never deleted'); END;
CREATE TRIGGER log_stays BEFORE UPDATE ON log BEGIN SELECT RAISE(ABORT, 'the log is never changed'); END;
CREATE TRIGGER log_lasts BEFORE DELETE ON log BEGIN SELECT RAISE(ABORT, 'the log is never deleted'); END;
PRAGMA user_version = {VERSION};
"""


class DeskError(Exception):
    """Something the caller can put right. The message is a sentence for people."""


@dataclass(frozen=True)
class Answer:
    """What the desk says to a repayment, or the treasurer's word on a request."""

    outcome: Literal["paid", "already_paid", "waiting_for_treasurer", "refused"]
    loan_id: str
    amount: str | None = None  # what was paid, or what is waiting
    payment_id: str | None = None
    request_id: str | None = None
    because: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Loan:
    loan_id: str
    member: str
    tool: str
    deposit: str
    kept_back: str
    open: str  # what is still to be paid
    lent_on: str
    returned_on: str | None
    state: Literal["out", "returned", "waiting_for_treasurer", "refused_by_treasurer", "nothing_left", "paid"]


@dataclass(frozen=True)
class Request:
    request_id: str
    loan: Loan
    amount: str
    why: str
    status: str


def fold(text: str) -> str:
    """A name as it is compared: 'Émile' and 'émile' are the same member, however the accent was typed."""
    return unicodedata.normalize("NFC", text).strip().casefold()


def tag(kind: str, number: int) -> str:
    return f"{kind}-{number:04d}"


def number(kind: str, text: str) -> int | None:
    """The number in an id such as LOAN-0003, or None if the text is no such id."""
    head, _, tail = text.strip().upper().partition("-")
    return int(tail) if head == kind and tail.isascii() and tail.isdigit() and len(tail) <= 9 else None


class Desk:
    def __init__(self, path: Path | str, now: Callable[[], datetime] = lambda: datetime.now().astimezone()) -> None:
        self.path = Path(path)
        self.now = now
        if not self.path.is_file():
            raise DeskError(f"There is no desk file at {self.path}. Make one with: deposit-desk init")
        with self._open() as db:
            try:
                version = db.execute("PRAGMA user_version").fetchone()[0]
            except sqlite3.OperationalError:  # locked, or not to be opened: that says nothing about the file
                raise
            except sqlite3.DatabaseError:
                version = None
        if version != VERSION:
            raise DeskError(f"{self.path} is not a desk file of this version.")

    @classmethod
    def create(
        cls,
        path: Path | str,
        now: Callable[[], datetime] = lambda: datetime.now().astimezone(),
        fill: Callable[[Desk], None] = lambda _: None,
    ) -> Desk:
        """Make the file under another name, and give it its own name when it is complete."""
        path = Path(path)
        taken = DeskError(f"{path} exists already, and it is not replaced.")
        if path.exists():
            raise taken
        try:
            handle, name = tempfile.mkstemp(suffix=".sqlite3", prefix="unfinished-", dir=path.parent)
            os.close(handle)
        except OSError as error:
            raise DeskError(f"Cannot write {path}: {error.strerror}.") from None
        draft = Path(name)
        try:
            db = sqlite3.connect(draft)
            db.executescript(SCHEMA)
            db.close()
            fill(cls(draft, now))
            try:
                os.link(draft, path)  # never replaces a file, not even one that has appeared since the question above
            except FileExistsError:
                raise taken from None
            except OSError:  # some file systems know no second name for a file
                if path.exists():
                    raise taken from None
                draft.rename(path)
        finally:
            draft.unlink(missing_ok=True)
        return cls(path, now)

    # -- the file ---------------------------------------------------------------------------------

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        # mode=rw never makes a new, empty file if the old one has been moved away.
        db = sqlite3.connect(f"{self.path.resolve().as_uri()}?mode=rw", uri=True, timeout=WAIT, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.create_function("fold", 1, fold, deterministic=True)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            yield db
        finally:
            db.close()

    @contextmanager
    def _write(self) -> Iterator[tuple[sqlite3.Connection, datetime]]:
        """One turn at the file, and one time for all that happens in it, also if midnight passes.

        IMMEDIATE takes the turn before the first look, so that nothing changes in between.
        """
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db, self.now()
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def _log(
        self,
        db: sqlite3.Connection,
        now: datetime,
        who: str,
        what: str,
        loan: str | None = None,
        cents: int | None = None,
        ref: str | None = None,
        why: str | None = None,
    ) -> None:
        db.execute(
            "INSERT INTO log (at, who, what, loan, cents, ref, why) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (now.isoformat(timespec="seconds"), who, what, loan, cents, ref, why),
        )

    # -- what people do ---------------------------------------------------------------------------

    def lend(self, member: str, tool: str, deposit: int, on: date | None = None) -> str:
        member, tool = member.strip(), tool.strip()
        if not member or not tool:
            raise DeskError("A loan needs the name of a member and the name of a tool.")
        if deposit <= 0:
            raise DeskError("A deposit is more than zero.")
        with self._write() as (db, now):
            day = self._day(now, on)
            row = db.execute(
                "INSERT INTO loans (member, tool, deposit, lent_on) VALUES (?, ?, ?, ?) RETURNING id",
                (member, tool, deposit, day.isoformat()),
            ).fetchone()
            loan_id = tag("LOAN", row["id"])
            self._log(db, now, "counter", "lent", loan_id, deposit)
        return loan_id

    def take_back(self, loan_id: str, kept: int | None = None, on: date | None = None) -> Loan:
        """A person has the tool in their hands. Saying it again corrects the entry, until the money is paid.

        None means "not said": what is in the file stays, the amount kept back as well as the day.
        """
        with self._write() as (db, now):
            loan = self._unpaid(db, loan_id)
            kept = int(loan["kept"]) if kept is None else kept
            if not 0 <= kept <= loan["deposit"]:
                raise DeskError(f"Between 0.00 and {dollars(loan['deposit'])} can be kept back from this deposit.")
            day = loan["returned_on"] if on is None and loan["returned_on"] else self._day(now, on).isoformat()
            if day < loan["lent_on"]:
                raise DeskError(f"The tool was lent on {loan['lent_on']}, so it cannot be back before that.")
            db.execute("UPDATE loans SET returned_on = ?, kept = ? WHERE id = ?", (day, kept, loan["id"]))
            if (day, kept) != (loan["returned_on"], loan["kept"]):
                self._void(db, now, loan["id"])
            self._log(db, now, "counter", "returned", tag("LOAN", loan["id"]), kept, why=f"back on {day}, kept back")
            return self._view(db, loan["id"])

    def undo_return(self, loan_id: str) -> Loan:
        """The return was entered for the wrong loan. The tool is out again, and nothing is kept back."""
        with self._write() as (db, now):
            loan = self._unpaid(db, loan_id)
            if loan["returned_on"] is None:
                raise DeskError(f"{tag('LOAN', loan['id'])} has no return to take back.")
            db.execute("UPDATE loans SET returned_on = NULL, kept = 0 WHERE id = ?", (loan["id"],))
            self._void(db, now, loan["id"])
            self._log(db, now, "counter", "return undone", tag("LOAN", loan["id"]))
            return self._view(db, loan["id"])

    def settle(self, request_id: str, approve: bool) -> Answer:
        """The treasurer's word. A yes pays at once, because it is about this loan and this amount and nothing else."""
        with self._write() as (db, now):
            wanted = number("REQ", request_id)
            request = db.execute("SELECT * FROM requests WHERE id = ?", (wanted,)).fetchone()
            if request is None or request["status"] not in ("waiting", "refused"):
                raise DeskError(f"{request_id} is not waiting for an answer.")
            loan = self._loan(db, tag("LOAN", request["loan"]))
            assert loan is not None
            loan_id, ref = tag("LOAN", loan["id"]), tag("REQ", request["id"])
            if not approve:
                db.execute("UPDATE requests SET status = 'refused' WHERE id = ?", (request["id"],))
                self._log(db, now, "treasurer", "refused", loan_id, request["cents"], ref)
                return Answer("refused", loan_id, request_id=ref, because=["The treasurer said no."])
            # The records may have changed since the question. A rule that allows no payment binds the treasurer too.
            decision = decide(self._facts(db, now, loan), Decimal(request["cents"]) / 100)
            if decision.verdict == "refuse":
                raise DeskError(f"{ref} cannot be paid any more: {decision.broken[0].sentence}")
            db.execute("UPDATE requests SET status = 'approved' WHERE id = ?", (request["id"],))
            return self._pay(db, now, "treasurer", loan, request["cents"], request["id"])

    # -- what the assistant may ask for -----------------------------------------------------------

    def repay(self, loan_id: str, amount: Decimal) -> Answer:
        with self._write() as (db, now):
            loan = self._loan(db, loan_id)
            if loan is None:
                self._log(db, now, "assistant", "refused", loan_id[:40], why="no_such_loan")
                return Answer("refused", loan_id, because=["There is no loan with this id."])
            loan_id = tag("LOAN", loan["id"])
            paid = db.execute("SELECT * FROM payments WHERE loan = ?", (loan["id"],)).fetchone()
            if paid is not None:  # a repeated call gets the first answer and moves no money
                ref = tag("PAY", paid["id"])
                self._log(db, now, "assistant", "asked again", loan_id, paid["cents"], ref)
                return Answer("already_paid", loan_id, dollars(paid["cents"]), ref)
            facts = self._facts(db, now, loan)
            decision = decide(facts, amount)
            why = [rule.sentence for rule in decision.broken]
            codes = ", ".join(rule.code for rule in decision.broken)
            if decision.verdict == "refuse":
                self._log(db, now, "assistant", "refused", loan_id, why=codes)
                return Answer("refused", loan_id, because=why)
            asked = db.execute(
                "SELECT * FROM requests WHERE loan = ? AND status IN ('waiting', 'refused')", (loan["id"],)
            ).fetchone()
            if asked is not None:
                ref, said_no = tag("REQ", asked["id"]), asked["status"] == "refused"
                self._log(db, now, "assistant", "asked again", loan_id, asked["cents"], ref)
                if said_no:
                    return Answer("refused", loan_id, request_id=ref, because=["The treasurer said no."])
                return Answer("waiting_for_treasurer", loan_id, dollars(asked["cents"]), request_id=ref, because=[asked["why"]])
            if decision.verdict == "pay":
                return self._pay(db, now, "assistant", loan, facts.open, None)
            row = db.execute(
                "INSERT INTO requests (loan, cents, why) VALUES (?, ?, ?) RETURNING id",
                (loan["id"], facts.open, " ".join(why)),
            ).fetchone()
            ref = tag("REQ", row["id"])
            self._log(db, now, "assistant", "sent to the treasurer", loan_id, facts.open, ref, codes)
            return Answer("waiting_for_treasurer", loan_id, dollars(facts.open), request_id=ref, because=why)

    def find(self, member: str | None = None, loan_id: str | None = None) -> list[Loan]:
        """The newest first."""
        with self._open() as db:
            wanted = None if loan_id is None else number("LOAN", loan_id)
            rows = db.execute(
                "SELECT id FROM loans WHERE (:member IS NULL OR fold(member) = fold(:member))"
                " AND (:loan IS NULL OR id = :id) ORDER BY id DESC",
                {"member": member, "loan": loan_id, "id": wanted},
            ).fetchall()
            return [self._view(db, row["id"]) for row in rows]

    def leave_note(self, queue: str, text: str) -> str:
        with self._write() as (db, now):
            today = now.date().isoformat()
            count = db.execute("SELECT count(*) FROM notes WHERE written_on = ?", (today,)).fetchone()[0]
            if count >= NOTES_A_DAY:
                raise DeskError(f"The desk takes {NOTES_A_DAY} notes a day, and today's are used up. Ask a person.")
            row = db.execute(
                "INSERT INTO notes (written_on, queue, text) VALUES (?, ?, ?) RETURNING id", (today, queue, text)
            ).fetchone()
            ref = tag("NOTE", row["id"])
            self._log(db, now, "assistant", "note", ref=ref, why=queue)
            return ref

    # -- looking ----------------------------------------------------------------------------------

    def requests(self, status: str = "waiting") -> list[Request]:
        with self._open() as db:
            rows = db.execute("SELECT * FROM requests WHERE status = ? ORDER BY id", (status,)).fetchall()
            return [
                Request(tag("REQ", r["id"]), self._view(db, r["loan"]), dollars(r["cents"]), r["why"], r["status"])
                for r in rows
            ]

    def notes(self) -> list[tuple[str, str, str, str]]:
        with self._open() as db:
            rows = db.execute("SELECT * FROM notes ORDER BY id").fetchall()
            return [(tag("NOTE", r["id"]), r["written_on"], r["queue"], r["text"]) for r in rows]

    def log(self) -> list[dict[str, str | int | None]]:
        with self._open() as db:
            return [dict(row) for row in db.execute("SELECT * FROM log ORDER BY id")]

    def audit(self) -> list[str]:
        """Compare the payments with the lines in the log. An empty list means that they tell the same story."""
        with self._open() as db:
            db.execute("BEGIN")  # one view of the file for all questions
            paid = {tag("PAY", r["id"]): (tag("LOAN", r["loan"]), r["cents"]) for r in db.execute("SELECT * FROM payments")}
            lines = [(r["ref"], (r["loan"], r["cents"])) for r in db.execute("SELECT * FROM log WHERE what = 'paid'")]
            numbers = [r["id"] for r in db.execute("SELECT id FROM log ORDER BY id")]
            # SQLite remembers the last number it gave out, so a line that is cut off at the end is missed as well.
            given = db.execute("SELECT coalesce(max(seq), 0) FROM sqlite_sequence WHERE name = 'log'").fetchone()[0]
        problems = [f"{ref} is a payment that the log does not know." for ref in paid if ref not in dict(lines)]
        problems += [f"{ref} is in the log and is no payment." for ref, _ in lines if ref not in paid]
        problems += [f"{ref} differs between the log and the payments." for ref, x in lines if paid.get(ref, x) != x]
        if len({ref for ref, _ in lines}) != len(lines):
            problems.append("The log has the same payment twice.")
        if numbers != list(range(1, given + 1)):
            problems.append("Lines are missing from the log.")
        return problems

    # -- the parts --------------------------------------------------------------------------------

    def _day(self, now: datetime, on: date | None) -> date:
        today = now.date()
        if on is not None and on > today:
            raise DeskError(f"{on} has not come yet.")
        return on or today

    def _loan(self, db: sqlite3.Connection, loan_id: str) -> sqlite3.Row | None:
        return db.execute("SELECT * FROM loans WHERE id = ?", (number("LOAN", loan_id),)).fetchone()

    def _unpaid(self, db: sqlite3.Connection, loan_id: str) -> sqlite3.Row:
        loan = self._loan(db, loan_id)
        if loan is None:
            raise DeskError(f"There is no loan {loan_id}.")
        if db.execute("SELECT 1 FROM payments WHERE loan = ?", (loan["id"],)).fetchone():
            raise DeskError(f"The deposit of {tag('LOAN', loan['id'])} is paid, so its return cannot be changed.")
        return loan

    def _void(self, db: sqlite3.Connection, now: datetime, loan: int) -> None:
        """A request, or a no, was about the return as it stood before."""
        for r in db.execute(
            "UPDATE requests SET status = 'void' WHERE loan = ? AND status IN ('waiting', 'refused') RETURNING id, cents",
            (loan,),
        ).fetchall():
            self._log(db, now, "counter", "request void", tag("LOAN", loan), r["cents"], tag("REQ", r["id"]))

    def _facts(self, db: sqlite3.Connection, now: datetime, loan: sqlite3.Row) -> Facts:
        today = now.date()
        paid_today = db.execute(
            "SELECT coalesce(sum(cents), 0) FROM payments WHERE paid_on = ? AND request IS NULL", (today.isoformat(),)
        ).fetchone()[0]
        back = loan["returned_on"]
        return Facts(loan["deposit"], loan["kept"], date.fromisoformat(back) if back else None, today, paid_today)

    def _pay(
        self, db: sqlite3.Connection, now: datetime, who: str, loan: sqlite3.Row, cents: int, request: int | None
    ) -> Answer:
        row = db.execute(
            "INSERT INTO payments (loan, cents, paid_on, request) VALUES (?, ?, ?, ?) RETURNING id",
            (loan["id"], cents, now.date().isoformat(), request),
        ).fetchone()
        loan_id, ref = tag("LOAN", loan["id"]), tag("PAY", row["id"])
        asked = None if request is None else tag("REQ", request)
        self._log(db, now, who, "paid", loan_id, cents, ref, asked)
        return Answer("paid", loan_id, dollars(cents), ref, asked)

    def _view(self, db: sqlite3.Connection, row_id: int) -> Loan:
        loan = db.execute("SELECT * FROM loans WHERE id = ?", (row_id,)).fetchone()
        paid = db.execute("SELECT 1 FROM payments WHERE loan = ?", (row_id,)).fetchone()
        asked = db.execute(
            "SELECT status FROM requests WHERE loan = ? AND status IN ('waiting', 'refused')", (row_id,)
        ).fetchone()
        left = loan["deposit"] - loan["kept"]
        if paid:
            state = "paid"
        elif loan["returned_on"] is None:
            state = "out"
        elif left == 0:
            state = "nothing_left"
        elif asked:
            state = "waiting_for_treasurer" if asked["status"] == "waiting" else "refused_by_treasurer"
        else:
            state = "returned"
        return Loan(
            tag("LOAN", row_id),
            loan["member"],
            loan["tool"],
            dollars(loan["deposit"]),
            dollars(loan["kept"]),
            dollars(0 if paid else left),
            loan["lent_on"],
            loan["returned_on"],
            state,
        )
