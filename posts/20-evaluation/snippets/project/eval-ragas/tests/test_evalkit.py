"""Offline tests for evalkit. stdlib + pytest only; no network, no key."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from evalkit import (
    answer_match,
    check_regression,
    load_golden_set,
    recall_at_k,
    score_run,
)
from evalkit.judge import faithfulness

FIXTURE = Path(__file__).parent / "fixtures" / "golden_set.json"


def test_recall_at_k():
    assert recall_at_k(["a", "b", "c"], {"b", "d"}, k=3) == 0.5
    assert recall_at_k(["b", "d"], {"b", "d"}, k=2) == 1.0
    assert recall_at_k(["x"], {"b"}, k=1) == 0.0
    assert recall_at_k(["x", "b"], {"b"}, k=1) == 0.0  # found, but below the top k
    with pytest.raises(ValueError):
        recall_at_k(["b"], {"b"}, k=0)
    with pytest.raises(ValueError):
        recall_at_k([], set(), k=1)  # a missing label must not score 1


def test_answer_match_is_normalised():
    assert answer_match("It is  0.1 times  the base input price.", "0.1 times the base input price") == 1.0
    assert answer_match("no idea", "0.1 times the base input price") == 0.0
    assert answer_match("THREE DAYS.", "three days") == 1.0
    with pytest.raises(ValueError):
        answer_match("any answer", " ")  # a missing label must not score 1


def test_load_and_score_a_run():
    cases = load_golden_set(FIXTURE)
    assert len(cases) == 3
    # a system that retrieves and answers q1/q2 well but misses q3
    outputs = {
        "q1": {"answer": "It costs 0.1 times the base input price.",
               "retrieved_ids": ["c_caching_1", "c_caching_2", "junk"]},
        "q2": {"answer": "Use 400 to 600 tokens for prose.",
               "retrieved_ids": ["c_chunk_1"]},
        "q3": {"answer": "not sure", "retrieved_ids": ["wrong"]},
    }
    scores = score_run(cases, outputs, k=5)
    assert scores["answer_match"] == 2 / 3
    # recall: q1 got both (1.0), q2 got its one (1.0), q3 got none (0.0) -> mean 2/3
    assert abs(scores["context_recall@5"] - 2 / 3) < 1e-9
    # a case without an output counts as a miss and is not left out of the mean
    del outputs["q2"]
    assert score_run(cases, outputs, k=5) == {"context_recall@5": 1 / 3, "answer_match": 1 / 3}


def test_gate_passes_when_metrics_hold():
    res = check_regression({"answer_match": 0.80}, {"answer_match": 0.82}, tolerance=0.05)
    assert res.passed  # 0.80 is within 0.05 of 0.82
    # a drop of exactly the tolerance passes, despite float rounding (0.20 - 0.15 > 0.05 in floats)
    assert check_regression({"m": 0.15}, {"m": 0.20}, tolerance=0.05).passed


def test_gate_fails_on_a_drop():
    res = check_regression({"answer_match": 0.70}, {"answer_match": 0.82}, tolerance=0.05)
    assert not res.passed
    assert "answer_match" in res.regressions


def test_gate_fails_on_a_missing_metric():
    res = check_regression({}, {"answer_match": 0.82})
    assert not res.passed
    assert res.regressions["answer_match"][1] is None


@pytest.mark.parametrize("current, base", [(float("nan"), 0.9), (0.9, float("nan"))])
def test_gate_fails_on_a_score_that_is_not_a_number(current, base):
    assert not check_regression({"faithfulness": current}, {"faithfulness": base}).passed


def test_gate_ignores_a_new_metric_and_a_rise():
    assert check_regression({"m": 0.9, "new": 0.1}, {"m": 0.5}).passed


def test_gate_allows_a_drop_of_0_05_by_default():
    assert check_regression({"m": 0.75}, {"m": 0.8}).passed
    assert not check_regression({"m": 0.749}, {"m": 0.8}).passed


def test_nothing_to_compare_is_an_error_and_not_a_pass():
    with pytest.raises(ValueError, match="baseline"):
        check_regression({"m": 0.9}, {})
    with pytest.raises(ValueError, match="cases"):
        score_run([], {})


def test_judge_needs_a_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        faithfulness("answer", "context")


@pytest.mark.parametrize("stop_reason", ["end_turn", "max_tokens", "refusal"])
def test_judge_accepts_only_a_finished_verdict(monkeypatch, stop_reason):
    reply = SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text='{"faithful": 1}')])
    client = SimpleNamespace(messages=SimpleNamespace(create=lambda **request: reply))
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=lambda: client))  # no real call
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-key")
    if stop_reason == "end_turn":
        assert faithfulness("answer", "context") == 1
    else:
        with pytest.raises(RuntimeError, match=stop_reason):
            faithfulness("answer", "context")
