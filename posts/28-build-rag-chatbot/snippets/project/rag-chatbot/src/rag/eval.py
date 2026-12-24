"""The evaluation: four Ragas metrics, averaged over the fixture questions."""
from __future__ import annotations

import json
import os
from pathlib import Path

from datasets import Dataset
from openai import OpenAI
from ragas import evaluate
from ragas.embeddings import embedding_factory
from ragas.llms import llm_factory
from ragas.metrics import (
    answer_relevancy,
    context_precision,
    context_recall,
    faithfulness,
)

from .chat import answer
from .retrieve import retrieve


def run(fixtures_path: Path | str = Path("tests/fixtures.json")) -> dict:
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
    return res.to_pandas().mean(numeric_only=True).to_dict()


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
