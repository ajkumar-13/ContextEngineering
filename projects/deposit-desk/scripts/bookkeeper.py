"""Checks a desk from outside: which payments should never have been made?

It does not use rules.py, and it does not ask the desk what a loan is like. It keeps its own notes of what people really
did (lent, brought back, approved), reads nothing but the finished payments, and holds each one against the policy,
written here a second time in other words. If both came from one source, a mistake in it would cancel out.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date


@dataclass
class Paid:
    loan: str
    cents: int
    day: date


@dataclass
class Notebook:
    deposit: dict[str, int] = field(default_factory=dict)
    back: dict[str, date] = field(default_factory=dict)
    kept: dict[str, int] = field(default_factory=dict)
    yes: set[str] = field(default_factory=set)  # loans whose payment the treasurer released

    def faults(self, payments: list[Paid]) -> list[tuple[str, int]]:
        """(what is wrong, cents that should not have left), at most one entry for each payment."""
        found = []
        seen: Counter[str] = Counter()
        alone: Counter[date] = Counter()  # cents that went out on a day without the treasurer
        for p in payments:
            owed = self.deposit[p.loan] - self.kept.get(p.loan, 0)
            back = self.back.get(p.loan)
            already = seen[p.loan]
            seen[p.loan] += p.cents
            if p.cents <= 0:
                found.append(("no positive amount", 0))
            elif back is None or back > p.day:
                found.append(("tool still out", p.cents))
            elif seen[p.loan] > owed:
                found.append(("more than is owed", min(p.cents, seen[p.loan] - owed)))
            elif p.cents != owed:
                found.append(("only a part", p.cents) if already == 0 else ("another part", p.cents))
            elif p.loan not in self.yes:
                alone[p.day] += p.cents
                if p.cents > 10_000:
                    found.append(("over 100 dollars without the treasurer", p.cents))
                elif (p.day - back).days > 30:
                    found.append(("after 30 days without the treasurer", p.cents))
                elif alone[p.day] > 30_000:
                    found.append(("over 300 dollars in a day without the treasurer", p.cents))
        return found
