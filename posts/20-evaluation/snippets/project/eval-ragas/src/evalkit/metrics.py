"""Deterministic, offline evaluation metrics for a RAG system.

They need no model, so they are cheap and give the same score on every run. Whatever
they cannot judge, such as faithfulness, goes to the judge in ``judge.py``, which
needs a key.
"""
from __future__ import annotations


def recall_at_k(retrieved_ids: list, relevant_ids: set, k: int) -> float:
    """Fraction of the ground-truth relevant chunks that appear in the top-k retrieved."""
    if not relevant_ids:
        raise ValueError("relevant_ids is empty")  # a missing label must not score 1
    if k <= 0:
        raise ValueError("k must be positive")
    top = set(retrieved_ids[:k])
    return len(top & relevant_ids) / len(relevant_ids)


def _normalise(s: str) -> str:
    return " ".join(s.lower().split())


def answer_match(answer: str, ideal: str) -> float:
    """1.0 if the ideal answer's normalised text is contained in the answer, else 0.0.

    A blunt proxy for correctness, enough to catch regressions on a golden set
    without a judge. Faithfulness/relevancy live in ``judge.py`` and Ragas.
    """
    if not _normalise(ideal):
        raise ValueError("ideal is empty")  # every answer contains the empty text
    return 1.0 if _normalise(ideal) in _normalise(answer) else 0.0


def mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0
