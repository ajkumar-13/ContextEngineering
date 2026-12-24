"""Six tests of the tools as plain functions: no host, no network, no key.

They pin what the code enforces. No test asks whether the tool is back, because
no code checks that.
"""
import sys
from pathlib import Path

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


def test_search_requires_some_input():
    try:
        search_loans()
    except ValueError:
        return
    assert False, "expected ValueError"


def test_repay_under_limit():
    r = repay_deposit(loan_id="LOAN-9001", amount=50, reason="ladder returned")
    assert r.ok is True and r.payment_id is not None


def test_repay_over_limit_requires_confirmation():
    r = repay_deposit(
        loan_id="LOAN-9004",
        amount=REPAY_LIMIT + 1,
        reason="press returned",
    )
    assert r.requires_confirmation and not r.ok


def test_repay_unknown_loan():
    r = repay_deposit(loan_id="LOAN-DOES-NOT-EXIST", amount=10, reason="test")
    assert not r.ok and r.reason == "loan_not_found"


def test_escalate_validates_queue():
    try:
        escalate_to_human(summary="enough characters here", queue="bogus")
    except Exception:
        return
    assert False, "expected validation error"
