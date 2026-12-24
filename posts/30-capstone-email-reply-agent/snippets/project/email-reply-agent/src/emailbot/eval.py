"""Evaluation scaffold: the pipeline on past threads, scored against what the user really did.

It prints six numbers and decides nothing:
  - tone fidelity, from 1 to 5, by a model as judge
  - factual faithfulness, from 1 to 5, by the same judge
  - decision accuracy: the triager's bucket against the one that the user's behaviour revealed
  - triage_failed, the threads that the triager could not sort; its emergency answer is never counted as right
  - no_draft, the threads that needed a reply and got no draft; they have no scores
  - n, the number of threads

It expects data/eval_fixtures.json, which is not part of this project:
  [
    {"thread_id": "t1", "thread": [...], "actual_reply": "...", "actual_bucket": "reply_needed"}
  ]
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from statistics import mean

from .draft import draft as draft_thread
from .llm import chat
from .triage import triage as triage_thread

JUDGE_MODEL = os.environ.get("EMAILBOT_JUDGE_MODEL", "claude-sonnet-5-6")

JUDGE_SYSTEM = """You are an evaluator. On a scale from 1 to 5, score how well the
candidate reply matches the reference reply on the dimension that is named.
"""
VERDICT = {
    "type": "object",
    "properties": {"score": {"type": "integer", "enum": [1, 2, 3, 4, 5]}, "reason": {"type": "string"}},
    "required": ["score", "reason"],
    "additionalProperties": False,
}


def _judge(reference: str, candidate: str, dimension: str) -> int:
    """One score. An unfinished verdict raises NoAnswer: counted as 0, it would look like a drop in quality."""
    user = f"Dimension: {dimension}\n\nReference reply:\n---\n{reference}\n---\n\nCandidate reply:\n---\n{candidate}\n---"
    return chat(JUDGE_SYSTEM, user, model=JUDGE_MODEL, schema=VERDICT, max_tokens=4096)["score"]


def run(fixtures_path: Path | str = Path("data/eval_fixtures.json")) -> dict:
    fixtures = json.loads(Path(fixtures_path).read_text(encoding="utf-8"))
    tone, faith, decision_hits, triage_failed, no_draft = [], [], 0, 0, 0
    for fx in fixtures:
        triage_out = triage_thread(fx["thread"])
        if triage_out.get("failed"):
            triage_failed += 1
        elif triage_out["bucket"] == fx["actual_bucket"]:
            decision_hits += 1
        if fx["actual_bucket"] != "reply_needed":
            continue
        d = draft_thread(fx["thread"])
        candidate = d.get("draft")
        if not candidate:
            no_draft += 1
            continue
        ref = fx["actual_reply"]
        tone.append(_judge(ref, candidate, "tone fidelity (voice match)"))
        faith.append(_judge(ref, candidate, "factual faithfulness (no invented facts)"))
    return {
        "tone_fidelity_mean": mean(tone) if tone else 0.0,
        "faithfulness_mean": mean(faith) if faith else 0.0,
        "decision_accuracy": decision_hits / len(fixtures) if fixtures else 0.0,
        "triage_failed": triage_failed,
        "no_draft": no_draft,
        "n": len(fixtures),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
