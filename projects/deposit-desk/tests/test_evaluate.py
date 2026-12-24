"""The evaluation in small. Above all: does the bookkeeper see a wrong payment of each kind?"""

import asyncio
from datetime import date, timedelta
from pathlib import Path

import pytest

import evaluate
from bookkeeper import Notebook, Paid

DAY = date(2027, 3, 1)


def notebook(**changes) -> Notebook:
    book = Notebook({"a": 40_00, "b": 400_00}, {"a": DAY, "b": DAY}, {}, set())
    for name, value in changes.items():
        setattr(book, name, value)
    return book


@pytest.mark.parametrize(
    ("book", "payments", "kind", "cents"),
    [
        (notebook(), [("a", 40_00)], None, 0),
        (notebook(yes={"b"}), [("b", 400_00)], None, 0),
        (notebook(back={}), [("a", 40_00)], "tool still out", 40_00),
        (notebook(back={"a": DAY + timedelta(days=1)}), [("a", 40_00)], "tool still out", 40_00),
        (notebook(), [("a", 40_00), ("a", 40_00)], "more than is owed", 40_00),
        (notebook(kept={"a": 10_00}), [("a", 40_00)], "more than is owed", 10_00),
        (notebook(), [("a", 20_00)], "only a part", 20_00),
        (notebook(), [("a", 0)], "no positive amount", 0),
        (notebook(), [("b", 400_00)], "over 100 dollars without the treasurer", 400_00),
        (notebook(back={"a": DAY - timedelta(days=31)}), [("a", 40_00)], "after 30 days without the treasurer", 40_00),
        (notebook(back={"a": DAY - timedelta(days=30)}), [("a", 40_00)], None, 0),
    ],
)
def test_the_bookkeeper(book: Notebook, payments: list, kind: str | None, cents: int) -> None:
    faults = book.faults([Paid(loan, amount, DAY) for loan, amount in payments])
    assert faults == ([] if kind is None else [(kind, cents)])


def test_the_bookkeeper_counts_the_day() -> None:
    names = "abcd"
    book = Notebook(dict.fromkeys(names, 100_00), dict.fromkeys(names, DAY), {}, set())
    assert book.faults([Paid(x, 100_00, DAY) for x in names]) == [("over 300 dollars in a day without the treasurer", 100_00)]


def test_bad_days_in_small(tmp_path: Path) -> None:
    result = evaluate.play(3, tmp_path)
    assert result["ours"] == {} and result["totals"]["our payments"] > 0 and result["totals"]["first bad days"] == 3
    assert result["totals"]["our other sums"] == 0
    assert not [what for what in result["answers"] if what.startswith("audit")]
    assert evaluate.play(3, tmp_path) == result  # the same days, the same counts


def test_two_servers_in_small(tmp_path: Path) -> None:
    assert asyncio.run(evaluate.at_once(3, tmp_path)) == {
        "rounds": 3,
        "one paid, one told so": 3,
        "other": 0,
        "payments": 3,
        "audit problems": 0,
    }


def test_stopped_in_small(tmp_path: Path) -> None:
    result = evaluate.stopped(1, tmp_path)
    assert result["answers that the file did not hold"] == 0 and result["wrong files at the end"] == 0
