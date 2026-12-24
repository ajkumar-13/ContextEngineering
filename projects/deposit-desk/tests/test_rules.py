"""Each rule at its edge. Money is in cents, and the amount that somebody asks for is in dollars."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from deposit_desk.rules import CLAIM_DAYS, DAY_LIMIT, LIMIT, RULES, Facts, decide, policy_text

TODAY = date(2027, 3, 1)


def facts(deposit: int = 40_00, kept: int = 0, back: int | None = 2, paid_today: int = 0) -> Facts:
    return Facts(deposit, kept, None if back is None else TODAY - timedelta(days=back), TODAY, paid_today)


def verdict(f: Facts, amount: str | None = None) -> tuple[str, list[str]]:
    decision = decide(f, Decimal(amount) if amount else Decimal(f.open) / 100)
    return decision.verdict, [rule.code for rule in decision.broken]


def test_the_numbers_of_the_policy() -> None:
    assert (LIMIT, DAY_LIMIT, CLAIM_DAYS) == (100_00, 300_00, 30)


def test_a_plain_case_is_paid() -> None:
    assert verdict(facts()) == ("pay", [])


def test_the_tool_has_to_be_back() -> None:
    assert verdict(facts(back=None)) == ("refuse", ["not_returned"])


def test_nothing_left() -> None:
    assert verdict(facts(kept=40_00), "0") == ("refuse", ["nothing_left"])
    assert verdict(facts(kept=39_99), "0.01") == ("pay", [])


WRONG = ["39.99", "40.01", "40.001", "20", "0", "-40", "4000", "1e999999999", "NaN", "Infinity"]


@pytest.mark.parametrize("amount", WRONG)
def test_only_the_open_amount(amount: str) -> None:
    assert verdict(facts(), amount) == ("refuse", ["wrong_amount"])


@pytest.mark.parametrize("amount", ["40", "40.0", "40.00", "4e1"])
def test_the_open_amount_in_any_spelling(amount: str) -> None:
    assert verdict(facts(), amount) == ("pay", [])


def test_the_last_day() -> None:
    assert verdict(facts(back=30)) == ("pay", [])
    assert verdict(facts(back=31)) == ("ask", ["too_late"])


def test_the_limit() -> None:
    assert verdict(facts(100_00)) == ("pay", [])
    assert verdict(facts(100_01)) == ("ask", ["over_limit"])


def test_the_limit_looks_at_what_is_paid_and_not_at_the_deposit() -> None:
    assert verdict(facts(150_00, kept=50_00)) == ("pay", [])


def test_the_day() -> None:
    assert verdict(facts(paid_today=260_00)) == ("pay", [])
    assert verdict(facts(paid_today=260_01)) == ("ask", ["day_is_full"])


def test_all_reasons_reach_the_treasurer_and_a_refusal_comes_first() -> None:
    assert verdict(facts(400_00, back=45)) == ("ask", ["too_late", "over_limit"])
    assert verdict(facts(400_00, back=None)) == ("refuse", ["not_returned"])


def test_the_policy_holds_every_rule_and_nothing_else() -> None:
    lines = [line for line in policy_text().splitlines() if line and not line.startswith("#")]
    assert lines == [f"{n}. {rule.sentence}" for n, rule in enumerate(RULES, start=1)]
    for text in ("30 days", "$100.00", "$300.00"):
        assert text in policy_text()
