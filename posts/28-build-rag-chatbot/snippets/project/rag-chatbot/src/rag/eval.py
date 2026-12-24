"""The evaluation: four Ragas metrics, averaged over the fixture questions."""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

from .chat import answer
from .retrieve import retrieve


def means(scores: list[dict]) -> dict:
    """The mean of each metric. If a score is missing, there is no mean, because the rest would hide the gap."""
    result = {}
    for metric in scores[0]:
        values = [row[metric] for row in scores]
        missing = sum(math.isnan(v) for v in values)    # Ragas returns NaN when a judge call fails
        if missing:
            print(f"{metric}: {missing} of {len(values)} scores missing", file=sys.stderr)
        result[metric] = None if missing else sum(values) / len(values)
    return result


def run(fixtures_path: Path | str = Path("tests/fixtures.json")) -> dict:
    # Imported here, because only an evaluation needs these large libraries.
    from datasets import Dataset
    from openai import OpenAI
    from ragas import evaluate
    from ragas.embeddings import embedding_factory
    from ragas.llms import llm_factory
    from ragas.metrics import answer_relevancy, context_precision, context_recall, faithfulness

    fixtures = json.loads(Path(fixtures_path).read_text(encoding="utf-8"))
    rows: list[dict] = []
    for fx in fixtures:
        out = answer(fx["question"])
        ctxs = [h["text"] for h in retrieve(fx["question"], k=5)]
        rows.append({
            "question": fx["question"],
            "answer": out["answer"],
            "contexts": ctxs,
            "ground_truth": fx["answer"],
        })
    # The judge comes from another provider than the model that wrote the answers.
    judge = llm_factory(os.environ.get("RAG_JUDGE_MODEL", "gpt-6-luna"), client=OpenAI(), max_tokens=4096)
    res = evaluate(
        Dataset.from_list(rows),
        metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
        llm=judge,
        embeddings=embedding_factory("text-embedding-3-small"),
    )
    return means(res.scores)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
