"""Fifteen tests of the tools as plain functions: no host, no network, no key.

They pin what the code enforces: take a check out of server.py, and a test fails.
No test asks whether the tool is back, because no code checks that.
"""
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server import (  # noqa: E402
    REPAY_LIMIT,
    escalate_to_human,
    repay_deposit,
    search_loans,
)


def test_search_by_email():
    r = search_loans(email="alex@example.com")
    assert r.count >= 1
    assert all(m["email"].lower() == "alex@example.com" for m in r.matches)


def test_search_by_loan_id():
    r = search_loans(loan_id="LOAN-9002")
    assert [m["id"] for m in r.matches] == ["LOAN-9002"]
    assert search_loans(email="anika@example.com", loan_id="LOAN-9002").count == 0  # both have to fit


def test_search_requires_some_input():
    try:
        search_loans()
    except ValueError:
        return
    assert False, "expected ValueError"


def test_search_refuses_a_number():
    with pytest.raises(ValidationError):
        search_loans(email=42)


def test_repay_under_limit():
    r = repay_deposit(loan_id="LOAN-9001", amount=50, reason="ladder returned")
    assert r.ok is True and r.payment_id is not None


def test_repay_exactly_at_limit():
    r = repay_deposit(loan_id="LOAN-9004", amount=REPAY_LIMIT, reason="press returned")
    assert REPAY_LIMIT == 100 and r.ok


def test_repay_one_cent_over_limit():
    r = repay_deposit(loan_id="LOAN-9004", amount=REPAY_LIMIT + 0.01, reason="press returned")
    assert r.requires_confirmation and not r.ok


def test_repay_over_limit_requires_confirmation():
    r = repay_deposit(
        loan_id="LOAN-9004",
        amount=REPAY_LIMIT + 1,
        reason="press returned",
    )
    assert r.requires_confirmation and not r.ok


def test_repay_over_deposit():
    # 40.01 is far below the limit, so only the deposit can stop it.
    r = repay_deposit(loan_id="LOAN-9002", amount=40.01, reason="drill returned")
    assert not r.ok and r.reason == "amount_exceeds_deposit"
    # 160 is over both. A person must not be asked about an amount that nobody is owed.
    r = repay_deposit(loan_id="LOAN-9001", amount=160, reason="ladder returned")
    assert r.reason == "amount_exceeds_deposit" and not r.requires_confirmation


def test_repay_refuses_bad_amounts():
    for amount in (0, -5, float("nan")):
        with pytest.raises(ValidationError):
            repay_deposit(loan_id="LOAN-9001", amount=amount, reason="ladder returned")


def test_repay_needs_a_reason():
    with pytest.raises(ValidationError):
        repay_deposit(loan_id="LOAN-9001", amount=50, reason="ok")


def test_repaying_twice_is_not_noticed():
    # A gap that the post leaves open: the server keeps no record of what it has paid.
    # Once you give it a ledger, this test has to fail. Then turn it round.
    first = repay_deposit(loan_id="LOAN-9002", amount=40, reason="drill returned")
    second = repay_deposit(loan_id="LOAN-9002", amount=40, reason="drill returned")
    assert first.ok and second.ok


def test_repay_unknown_loan():
    r = repay_deposit(loan_id="LOAN-DOES-NOT-EXIST", amount=10, reason="test")
    assert not r.ok and r.reason == "loan_not_found"


def test_escalate_needs_a_summary():
    with pytest.raises(ValidationError):
        escalate_to_human(summary="help")


def test_escalate_validates_queue():
    try:
        escalate_to_human(summary="enough characters here", queue="bogus")
    except Exception:
        return
    assert False, "expected validation error"
