"""evalkit: a small evaluation harness for retrieval-augmented generation (RAG).

    Offline, with tests:
        metrics    : recall@k and answer_match
        goldenset  : load a JSON golden set and score a run against it
        gate       : the regression gate that blocks a change when a score drops

    Needs a key, and is imported only when you use it:
        judge      : an LLM judge for faithfulness

The core needs no other library, so the gate runs in continuous integration (CI) without a key.
Ragas is the ready-made alternative for metrics that need a judge.
"""
from __future__ import annotations

from .gate import DEFAULT_TOLERANCE, GateResult, check_regression
from .goldenset import Case, load_golden_set, score_run
from .metrics import answer_match, mean, recall_at_k

__all__ = [
    "Case",
    "DEFAULT_TOLERANCE",
    "GateResult",
    "answer_match",
    "check_regression",
    "load_golden_set",
    "mean",
    "recall_at_k",
    "score_run",
]

__version__ = "0.1.0"
