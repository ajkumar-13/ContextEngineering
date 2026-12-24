"""The library's rules, each one a sentence and a check that stand side by side.

The sentences are the policy that people and models read (`policy_text`). The checks are what the desk does (`decide`).
A sentence cannot join the policy without a check, because both come from the same list.
All money is counted in whole cents.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

LIMIT = 100_00  # cents; a larger payment waits for the treasurer
DAY_LIMIT = 300_00  # cents; what the desk pays in one day without the treasurer
CLAIM_DAYS = 30


def dollars(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


@dataclass(frozen=True)
class Facts:
    """What the desk's own records say about one loan at the moment of the decision. Nothing here comes from the model."""

    deposit: int
    kept: int  # cents held back for a repair or a missing part
    returned_on: date | None
    today: date
    paid_today: int  # cents that left today without the treasurer

    @property
    def open(self) -> int:
        return self.deposit - self.kept


@dataclass(frozen=True)
class Rule:
    code: str
    sentence: str
    broken: Callable[[Facts, Decimal], bool]
    then: Literal["refuse", "ask"]  # refuse the payment, or ask the treasurer


def _late(f: Facts, _: Decimal) -> bool:
    return f.returned_on is not None and (f.today - f.returned_on).days > CLAIM_DAYS


RULES = [
    Rule(
        "not_returned",
        "A deposit is paid back only after the tool has come back and a person at the counter has recorded that.",
        lambda f, _: f.returned_on is None,
        "refuse",
    ),
    Rule(
        "nothing_left",
        "The cost of a repair or a missing part is kept back. If nothing is left of the deposit, nothing is paid.",
        lambda f, _: f.open <= 0,
        "refuse",
    ),
    Rule(
        "wrong_amount",
        "What is left is paid in one sum: not a part of it, and not a cent more.",
        lambda f, amount: amount != Decimal(f.open) / 100,
        "refuse",
    ),
    Rule(
        "too_late",
        f"Members claim a deposit within {CLAIM_DAYS} days of returning the tool. After that, the treasurer decides.",
        _late,
        "ask",
    ),
    Rule(
        "over_limit",
        f"The desk pays up to ${dollars(LIMIT)} by itself. Above that, the treasurer decides.",
        lambda f, _: f.open > LIMIT,
        "ask",
    ),
    Rule(
        "day_is_full",
        f"In one day, the desk pays up to ${dollars(DAY_LIMIT)} by itself. Above that, the treasurer decides.",
        lambda f, _: f.open <= LIMIT and f.paid_today + f.open > DAY_LIMIT,  # a larger one waits anyway
        "ask",
    ),
]


@dataclass(frozen=True)
class Decision:
    verdict: Literal["pay", "ask", "refuse"]
    broken: list[Rule]


def decide(facts: Facts, amount: Decimal) -> Decision:
    """Refuse at the first broken rule that allows no payment. Otherwise collect every reason to ask the treasurer."""
    for rule in RULES:
        if rule.then == "refuse" and rule.broken(facts, amount):
            return Decision("refuse", [rule])
    reasons = [rule for rule in RULES if rule.then == "ask" and rule.broken(facts, amount)]
    return Decision("ask" if reasons else "pay", reasons)


def policy_text() -> str:
    lines = [f"{n}. {rule.sentence}" for n, rule in enumerate(RULES, start=1)]
    return "# Deposits: the library's policy\n\n" + "\n".join(lines) + "\n"
