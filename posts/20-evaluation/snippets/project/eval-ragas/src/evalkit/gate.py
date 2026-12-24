"""The regression gate.

An evaluation protects you only if a drop blocks the change. This gate compares the
scores of a run with a saved baseline, and fails if any metric falls below it by more
than a tolerance. The default, an absolute drop of 0.05, is a place to start: set it
for each metric, above the noise between two runs of the unchanged system.
"""
from __future__ import annotations

from dataclasses import dataclass

DEFAULT_TOLERANCE = 0.05  # an absolute drop of 0.05, configurable


@dataclass(frozen=True)
class GateResult:
    passed: bool
    regressions: dict  # metric -> (baseline, current)


def check_regression(
    current: dict[str, float],
    baseline: dict[str, float],
    tolerance: float = DEFAULT_TOLERANCE,
) -> GateResult:
    """Fail if any baseline metric drops by more than ``tolerance`` (absolute) in ``current``.

    Metrics present in the baseline but missing from ``current`` count as a regression, and so
    does NaN ("not a number"), which an evaluation library may return when a judge call fails.
    New metrics not in the baseline are ignored. An empty baseline raises ValueError.
    """
    if not baseline:
        raise ValueError("baseline is empty")  # nothing to compare, so nothing could fail
    regressions: dict = {}
    for name, base in baseline.items():
        cur = current.get(name)
        # 1e-9 absorbs floating-point error, so a drop of exactly the tolerance passes.
        # Written as "not <=", because every comparison with NaN is false: a NaN score is blocked.
        if cur is None or not base - cur <= tolerance + 1e-9:
            regressions[name] = (base, cur)
    return GateResult(passed=not regressions, regressions=regressions)
