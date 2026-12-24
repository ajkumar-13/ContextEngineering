"""The desk and its file: what is remembered, what happens once, and what the file refuses by itself."""

import os
import sqlite3
import threading
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from deposit_desk.desk import NOTES_A_DAY, Answer, Desk, DeskError


def returned(desk: Desk, deposit: int = 40_00, kept: int = 0) -> str:
    loan_id = desk.lend("mira", "drill", deposit)
    desk.take_back(loan_id, kept)
    return loan_id


def repay(desk: Desk, loan_id: str, amount: str = "40.00") -> Answer:
    return desk.repay(loan_id, Decimal(amount))


def lines(desk: Desk, what: str) -> list[dict[str, str | int | None]]:
    return [line for line in desk.log() if line["what"] == what]


def test_paid_once_and_remembered(desk: Desk) -> None:
    loan_id = returned(desk)
    first = repay(desk, loan_id)
    assert (first.outcome, first.amount, first.payment_id) == ("paid", "40.00", "PAY-0001")
    again = repay(Desk(desk.path), loan_id)  # a new program with the same file
    assert (again.outcome, again.amount, again.payment_id) == ("already_paid", "40.00", "PAY-0001")
    assert repay(desk, loan_id, "5").outcome == "already_paid"
    assert len(lines(desk, "paid")) == 1 and len(lines(desk, "asked again")) == 2


def test_the_tool_is_out(desk: Desk) -> None:
    loan_id = desk.lend("mira", "drill", 40_00)
    answer = repay(desk, loan_id)
    assert answer.outcome == "refused" and "come back" in answer.because[0]
    assert lines(desk, "refused")[0]["why"] == "not_returned"


@pytest.mark.parametrize(
    "loan_id", ["LOAN-0009", "", "LOAN-", "LOAN-x", "PAY-0001", "1", "LOAN-\u0661", "LOAN--1", "x" * 500, "LOAN-" + "9" * 30]
)
def test_no_such_loan(desk: Desk, loan_id: str) -> None:
    returned(desk)
    assert repay(desk, loan_id).because == ["There is no loan with this id."]
    assert len(str(lines(desk, "refused")[0]["loan"])) <= 40


def test_a_loan_id_in_another_spelling_is_the_same_loan(desk: Desk) -> None:
    returned(desk)
    assert repay(desk, " loan-1 ").outcome == "paid"
    assert repay(desk, "LOAN-0001").outcome == "already_paid"


def test_a_large_payment_waits_and_a_yes_pays_it(desk: Desk) -> None:
    loan_id = returned(desk, 400_00)
    asked = repay(desk, loan_id, "400")
    assert (asked.outcome, asked.amount, asked.request_id, asked.payment_id) == (
        "waiting_for_treasurer",
        "400.00",
        "REQ-0001",
        None,
    )
    assert repay(desk, loan_id, "400") == asked  # no second request
    assert [r.request_id for r in desk.requests()] == ["REQ-0001"]
    assert lines(desk, "paid") == []
    done = desk.settle("REQ-0001", approve=True)
    assert (done.outcome, done.amount, done.request_id) == ("paid", "400.00", "REQ-0001")
    assert repay(desk, loan_id, "400").payment_id == done.payment_id
    assert lines(desk, "paid")[0]["who"] == "treasurer" and desk.requests() == []


def test_a_no_holds_until_the_treasurer_changes_it(desk: Desk) -> None:
    loan_id = returned(desk, 400_00)
    repay(desk, loan_id, "400")
    desk.settle("REQ-0001", approve=False)
    assert repay(desk, loan_id, "400").because == ["The treasurer said no."]
    assert desk.requests() == [] and desk.find(loan_id=loan_id)[0].state == "refused_by_treasurer"
    assert desk.settle("REQ-0001", approve=True).outcome == "paid"


def test_a_request_is_answered_once(desk: Desk) -> None:
    repay(desk, returned(desk, 400_00), "400")
    desk.settle("REQ-0001", approve=True)
    for request in ("REQ-0001", "REQ-0002", "LOAN-0001", ""):
        with pytest.raises(DeskError, match="not waiting"):
            desk.settle(request, approve=True)
    assert len(lines(desk, "paid")) == 1


def test_a_corrected_return_cancels_the_question(desk: Desk) -> None:
    loan_id = returned(desk, 400_00)
    repay(desk, loan_id, "400")
    desk.take_back(loan_id, 50_00)  # somebody has found a crack
    with pytest.raises(DeskError, match="not waiting"):
        desk.settle("REQ-0001", approve=True)
    assert repay(desk, loan_id, "400").outcome == "refused"
    assert repay(desk, loan_id, "350").request_id == "REQ-0002"


def test_a_yes_cannot_break_a_rule(desk: Desk) -> None:
    loan_id = returned(desk, 400_00)
    repay(desk, loan_id, "400")
    db = sqlite3.connect(desk.path)  # the records change without the desk
    db.execute("UPDATE loans SET kept = 5000")
    db.commit()
    db.close()
    with pytest.raises(DeskError, match="one sum"):
        desk.settle("REQ-0001", approve=True)
    assert lines(desk, "paid") == [] and len(desk.requests()) == 1


def test_the_day_limit_counts_what_left_without_the_treasurer(desk: Desk, clock) -> None:
    big = returned(desk, 400_00)
    repay(desk, big, "400")
    desk.settle("REQ-0001", approve=True)
    loans = [returned(desk, 100_00) for _ in range(5)]
    assert [repay(desk, loan, "100").outcome for loan in loans[:4]] == ["paid"] * 3 + ["waiting_for_treasurer"]
    clock.sleep(1)
    assert repay(desk, loans[4], "100").outcome == "paid"
    waiting = repay(desk, loans[3], "100")  # yesterday's question stays a question, with its reason
    assert waiting.outcome == "waiting_for_treasurer" and "In one day" in waiting.because[0]


def test_after_thirty_days(desk: Desk, clock) -> None:
    one, two = returned(desk), returned(desk)
    clock.sleep(30)
    assert repay(desk, one).outcome == "paid"
    clock.sleep(1)
    assert repay(desk, two).outcome == "waiting_for_treasurer"


def test_what_people_enter_is_checked(desk: Desk) -> None:
    for member, tool, deposit in ((" ", "drill", 1), ("juna", " ", 1), ("juna", "drill", 0), ("juna", "drill", -1)):
        with pytest.raises(DeskError):
            desk.lend(member, tool, deposit)
    with pytest.raises(DeskError, match="not come yet"):
        desk.lend("juna", "drill", 1, on=date(2027, 3, 2))
    loan_id = desk.lend("juna", "drill", 40_00)
    for kept, on in ((-1, None), (40_01, None), (0, date(2027, 2, 28)), (0, date(2027, 3, 2))):
        with pytest.raises(DeskError):
            desk.take_back(loan_id, kept, on)
    with pytest.raises(DeskError, match="no loan"):
        desk.take_back("LOAN-0007")
    assert desk.find(loan_id=loan_id)[0].state == "out"


def test_a_return_can_be_corrected_until_the_money_is_paid(desk: Desk, clock) -> None:
    loan_id = returned(desk)
    clock.sleep(3)
    loan = desk.take_back(loan_id, 10_00)
    assert (loan.open, loan.kept_back, loan.returned_on) == ("30.00", "10.00", "2027-03-01")  # the first day stays
    assert desk.take_back(loan_id, 10_00, on=date(2027, 3, 3)).returned_on == "2027-03-03"
    repay(desk, loan_id, "30")
    with pytest.raises(DeskError, match="is paid"):
        desk.take_back(loan_id, 0)


def test_what_is_not_said_stays(desk: Desk, clock) -> None:
    loan_id = returned(desk, 400_00, kept=50_00)
    clock.sleep(1)
    loan = desk.take_back(loan_id, on=date(2027, 3, 2))  # only the day is corrected
    assert (loan.kept_back, loan.returned_on) == ("50.00", "2027-03-02")
    assert desk.take_back(loan_id).kept_back == "50.00"
    assert desk.take_back(loan_id, 0).kept_back == "0.00"


@pytest.mark.parametrize("change", [{"kept": 0}, {"kept": 60_00}, {"on": date(2027, 3, 2)}])
@pytest.mark.parametrize("refused", [False, True])
def test_a_correction_voids_the_question_and_says_so(desk: Desk, clock, change: dict, refused: bool) -> None:
    loan_id = returned(desk, 400_00, kept=50_00)
    repay(desk, loan_id, "350")
    clock.sleep(1)
    if refused:
        desk.settle("REQ-0001", approve=False)
    desk.take_back(loan_id)  # nothing has changed, so the question stays
    assert not lines(desk, "request void") and desk.find(loan_id=loan_id)[0].state != "returned"
    desk.take_back(loan_id, **change)
    assert desk.find(loan_id=loan_id)[0].state == "returned"
    void = lines(desk, "request void")
    assert [(x["who"], x["loan"], x["cents"], x["ref"]) for x in void] == [("counter", loan_id, 350_00, "REQ-0001")]
    with pytest.raises(DeskError, match="not waiting"):
        desk.settle("REQ-0001", approve=True)
    desk.take_back(loan_id, 10_00)
    assert len(lines(desk, "request void")) == 1  # void once


def test_a_return_on_the_wrong_loan_is_undone(desk: Desk) -> None:
    loan_id = returned(desk, 400_00, kept=50_00)
    repay(desk, loan_id, "350")
    loan = desk.undo_return(loan_id)
    assert (loan.state, loan.returned_on, loan.kept_back) == ("out", None, "0.00") and desk.requests() == []
    assert len(lines(desk, "return undone")) == 1 and len(lines(desk, "request void")) == 1
    assert repay(desk, loan_id, "350").outcome == "refused"
    with pytest.raises(DeskError, match="no return"):
        desk.undo_return(loan_id)
    paid = returned(desk)
    repay(desk, paid)
    with pytest.raises(DeskError, match="is paid"):
        desk.undo_return(paid)


def test_midnight_passes_during_a_payment(desk: Desk) -> None:
    loans = [returned(desk, 100_00) for _ in range(4)]
    for loan_id in loans[:3]:
        repay(desk, loan_id, "100")
    times = [datetime(2027, 3, 1, 23, 59, 59), *[datetime(2027, 3, 2)] * 9]
    desk.now = lambda: times.pop(0)
    assert repay(desk, loans[3], "100").outcome == "waiting_for_treasurer"
    late = returned(Desk(desk.path, lambda: datetime(2027, 3, 1)), 50_00)
    times[:] = [datetime(2027, 3, 2, 23, 59, 59), *[datetime(2027, 3, 3)] * 9]
    assert repay(desk, late, "50").outcome == "paid"
    db = sqlite3.connect(desk.path)
    paid_on = db.execute("SELECT paid_on FROM payments ORDER BY id DESC").fetchone()[0]
    db.close()
    assert paid_on == "2027-03-02" and desk.log()[-1]["at"] == "2027-03-02T23:59:59"


def test_a_name_is_found_in_every_spelling(desk: Desk) -> None:
    desk.lend("Émile", "drill", 1)
    for name in ("Émile", "émile", " ÉMILE ", "e\u0301mile"):
        assert len(desk.find(member=name)) == 1
    assert desk.find(member="emile") == []


def test_find(desk: Desk) -> None:
    returned(desk)
    desk.lend("oskar", "ladder", 60_00)
    assert [x.loan_id for x in desk.find()] == ["LOAN-0002", "LOAN-0001"]
    assert [x.tool for x in desk.find(member=" MIRA ")] == ["drill"]
    assert desk.find(member="mira", loan_id="LOAN-0002") == []
    assert desk.find(loan_id="nonsense") == [] and desk.find(member="%") == []


def test_states(desk: Desk) -> None:
    nothing = returned(desk, 20_00, kept=20_00)
    paid = returned(desk)
    repay(desk, paid)
    big = returned(desk, 400_00)
    assert desk.find(loan_id=big)[0].state == "returned"
    repay(desk, big, "400")
    assert [desk.find(loan_id=x)[0].state for x in (nothing, paid, big)] == [
        "nothing_left",
        "paid",
        "waiting_for_treasurer",
    ]
    assert desk.find(loan_id=paid)[0].open == "0.00"


def test_notes_have_numbers_and_an_end(desk: Desk, clock) -> None:
    same = [desk.leave_note("counter", "The same words, every time") for _ in range(NOTES_A_DAY)]
    assert len(set(same)) == NOTES_A_DAY
    with pytest.raises(DeskError, match="notes a day"):
        desk.leave_note("counter", "One more")
    clock.sleep(1)
    assert desk.leave_note("repairs", "A new day") == "NOTE-0021"
    assert desk.notes()[-1][2:] == ("repairs", "A new day")


def test_every_decision_is_in_the_log(desk: Desk) -> None:
    small, big = returned(desk), returned(desk, 400_00)
    repay(desk, small, "1")
    repay(desk, small)
    repay(desk, small)
    repay(desk, big, "400")
    repay(desk, big, "400")
    desk.settle("REQ-0001", approve=False)
    desk.settle("REQ-0001", approve=True)
    desk.leave_note("counter", "Call Mira back")
    columns = ("who", "what", "loan", "cents", "ref", "why")
    assert [tuple(line[c] for c in columns) for line in desk.log()] == [
        ("counter", "lent", small, 40_00, None, None),
        ("counter", "returned", small, 0, None, "back on 2027-03-01, kept back"),
        ("counter", "lent", big, 400_00, None, None),
        ("counter", "returned", big, 0, None, "back on 2027-03-01, kept back"),
        ("assistant", "refused", small, None, None, "wrong_amount"),
        ("assistant", "paid", small, 40_00, "PAY-0001", None),
        ("assistant", "asked again", small, 40_00, "PAY-0001", None),
        ("assistant", "sent to the treasurer", big, 400_00, "REQ-0001", "over_limit"),
        ("assistant", "asked again", big, 400_00, "REQ-0001", None),
        ("treasurer", "refused", big, 400_00, "REQ-0001", None),
        ("treasurer", "paid", big, 400_00, "PAY-0002", "REQ-0001"),
        ("assistant", "note", None, None, "NOTE-0001", "counter"),
    ]
    assert desk.log()[0]["at"] == "2027-03-01T09:00:00"


# -- the file ---------------------------------------------------------------------------------------


def test_the_tables_refuse_what_the_rules_would_refuse(desk: Desk) -> None:
    loan_id = returned(desk)
    returned(desk, 400_00)
    repay(desk, loan_id)
    db = sqlite3.connect(desk.path, isolation_level=None)
    pay = "INSERT INTO payments (loan, cents, paid_on, request) VALUES (?, ?, '2027-03-01', NULL)"
    for loan, cents in ((1, 40_00), (2, 100_01), (2, 0), (2, -5), (2, 1.5)):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(pay, (loan, cents))
    for loan in (3, 4):
        db.execute("INSERT INTO loans (id, member, tool, deposit, lent_on) VALUES (?, 'x', 'x', 40000, '')", (loan,))
    db.execute("INSERT INTO requests (id, loan, cents, why) VALUES (7, 3, 40000, '')")
    allowed = "INSERT INTO payments (loan, cents, paid_on, request) VALUES (?, 40000, '', 7)"
    db.execute(allowed, (3,))
    with pytest.raises(sqlite3.IntegrityError, match="request"):
        db.execute(allowed, (4,))  # one yes is good for one payment
    ask = "INSERT INTO requests (loan, cents, why) VALUES (?, 1, '')"
    db.execute(ask, (2,))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(ask, (2,))  # a second open question about one loan
    for change in (
        "UPDATE payments SET cents = 1",
        "DELETE FROM payments",
        "UPDATE log SET who = 'x'",
        "DELETE FROM log",
    ):
        with pytest.raises(sqlite3.IntegrityError, match="never"):
            db.execute(change)
    db.close()


def test_a_payment_and_its_line_in_the_log_come_together(desk: Desk, monkeypatch) -> None:
    loan_id = returned(desk)

    def broken(*_: object, **__: object) -> None:
        raise RuntimeError("no log")

    with monkeypatch.context() as patch:
        patch.setattr(Desk, "_log", broken)
        with pytest.raises(RuntimeError):
            repay(desk, loan_id)
    assert desk.find(loan_id=loan_id)[0].state == "returned"
    assert repay(desk, loan_id).outcome == "paid" and desk.audit() == []


def test_the_audit_sees_a_difference(desk: Desk) -> None:
    repay(desk, returned(desk))
    repay(desk, returned(desk))
    assert desk.audit() == []
    db = sqlite3.connect(desk.path, isolation_level=None)
    db.execute("DROP TRIGGER payments_stay")  # whoever can write the file can do this
    db.execute("DROP TRIGGER log_lasts")
    db.execute("UPDATE payments SET cents = 4100 WHERE id = 1")
    assert any("PAY-0001 differs" in p for p in desk.audit())
    db.execute("DELETE FROM log WHERE ref = 'PAY-0002'")
    assert any("PAY-0002 is a payment" in p for p in desk.audit()) and "Lines are missing from the log." in desk.audit()
    db.execute("INSERT INTO log (at, who, what, loan, cents, ref) VALUES ('', '', 'paid', '', 1, 'PAY-0009')")
    db.execute("INSERT INTO log (at, who, what, loan, cents, ref) VALUES ('', '', 'paid', '', 1, 'PAY-0009')")
    assert any("PAY-0009 is in the log" in p for p in desk.audit()) and any("twice" in p for p in desk.audit())
    db.close()


def test_many_at_once_pay_once(desk: Desk) -> None:
    loan_id = returned(desk)
    start, answers = threading.Barrier(8), []

    def ask() -> None:
        start.wait()
        answers.append(repay(desk, loan_id))

    threads = [threading.Thread(target=ask) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(a.outcome for a in answers) == ["already_paid"] * 7 + ["paid"]
    assert {a.payment_id for a in answers} == {"PAY-0001"} and desk.audit() == []


def test_many_at_once_stay_under_the_day_limit(desk: Desk) -> None:
    loans = [returned(desk, 100_00) for _ in range(8)]
    start, answers = threading.Barrier(8), []

    def ask(loan_id: str) -> None:
        start.wait()
        answers.append(repay(desk, loan_id, "100").outcome)

    threads = [threading.Thread(target=ask, args=(x,)) for x in loans]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert answers.count("paid") == 3


def test_files_that_are_no_desk(tmp_path: Path, desk: Desk) -> None:
    with pytest.raises(DeskError, match="no desk file"):
        Desk(tmp_path / "none.sqlite3")
    assert not (tmp_path / "none.sqlite3").exists()
    (tmp_path / "text").write_text("hello " * 500, encoding="utf-8")
    (tmp_path / "empty").write_bytes(b"")
    for name in ("text", "empty"):
        with pytest.raises(DeskError, match="not a desk file"):
            Desk(tmp_path / name)
    with pytest.raises(DeskError, match="exists already"):
        Desk.create(desk.path)
    with pytest.raises(DeskError, match="Cannot write"):
        Desk.create(tmp_path / "no" / "folder.sqlite3")


def test_a_folder_with_strange_letters(tmp_path: Path) -> None:
    folder = tmp_path / "Bücher #1 100% & co"
    folder.mkdir()
    assert repay(Desk.create(folder / "desk.sqlite3"), "LOAN-0001").outcome == "refused"


def test_a_locked_file_is_not_called_a_wrong_one(desk: Desk, monkeypatch) -> None:
    monkeypatch.setattr("deposit_desk.desk.WAIT", 0)
    db = sqlite3.connect(desk.path, isolation_level=None)
    db.execute("BEGIN EXCLUSIVE")
    with pytest.raises(sqlite3.OperationalError, match="locked"):
        Desk(desk.path)
    db.close()


@pytest.mark.parametrize("no_links", [False, True])
def test_a_new_file_appears_complete_or_not_at_all(tmp_path: Path, monkeypatch, no_links: bool) -> None:
    file = tmp_path / "new.sqlite3"

    def killed(half: Desk) -> None:
        half.lend("mira", "drill", 1)
        assert not file.exists()
        raise KeyboardInterrupt

    if no_links:

        def link(*_: object) -> None:
            raise OSError("not on this file system")

        monkeypatch.setattr(os, "link", link)
    with pytest.raises(KeyboardInterrupt):
        Desk.create(file, fill=killed)
    assert list(tmp_path.iterdir()) == []

    def overtaken(_: Desk) -> None:
        file.write_text("somebody was faster", encoding="utf-8")

    with pytest.raises(DeskError, match="exists already"):
        Desk.create(file, fill=overtaken)
    assert file.read_text(encoding="utf-8") == "somebody was faster"
    file.unlink()

    def one_loan(new: Desk) -> None:
        returned(new)

    assert repay(Desk.create(file, fill=one_loan), "LOAN-0001").outcome == "paid"
    assert list(tmp_path.iterdir()) == [file]
