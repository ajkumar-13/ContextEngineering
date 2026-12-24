"""An LLM judge for faithfulness: a scaffold that needs a key and is not run here.

A judge scores what the deterministic metrics cannot, for example whether the retrieved context
supports every claim of an answer. It is useful and biased. Judges can favour the first of two answers
(position bias) and the longer one (verbosity bias), and they may favour answers from their own model
(self-preference, which Zheng et al. 2023 could not establish). The rubric and the comments below name
a remedy for each.

The SDK (software development kit) is imported inside the function, so the offline tests need neither
the package nor a key.
"""
from __future__ import annotations

import json
import os

_FAITHFULNESS_RUBRIC = """\
You are grading whether an ANSWER is faithful to the CONTEXT.
Score 1 only if EVERY claim in the answer is supported by the context; else 0.
Judge only faithfulness, not style or length. Ignore how long the answer is.
"""

# The reply has to be a JSON object with one field, 0 or 1, so there is no free text to interpret.
_VERDICT_SCHEMA = {
    "type": "object",
    "properties": {"faithful": {"type": "integer", "enum": [0, 1]}},
    "required": ["faithful"],
    "additionalProperties": False,
}


def faithfulness(answer: str, context: str, model: str = "claude-sonnet-5-6") -> int:
    """Ask a model whether the answer is fully supported by the context. Returns 0 or 1.

    Requires ANTHROPIC_API_KEY and the ``anthropic`` package. Raises RuntimeError if one is
    missing, or if the model did not finish its verdict.
    """
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY not set: the judge is the online layer.")
    try:
        import anthropic
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("Install the online extra: pip install '.[online]'") from e

    client = anthropic.Anthropic()
    resp = client.messages.create(
        model=model,
        max_tokens=4096,  # the verdict is tiny, but the model's thinking counts towards this limit
        system=_FAITHFULNESS_RUBRIC,
        messages=[{"role": "user", "content": f"CONTEXT:\n{context}\n\nANSWER:\n{answer}"}],
        output_config={"format": {"type": "json_schema", "schema": _VERDICT_SCHEMA}},
    )
    # A refusal or a cut-off reply is no verdict. Counted as 0, it would look like a drop in quality.
    if resp.stop_reason != "end_turn":
        raise RuntimeError(f"No verdict: {resp.stop_reason}")
    text = "".join(block.text for block in resp.content if block.type == "text")
    return json.loads(text)["faithful"]

# When a judge compares two answers, run each pair in both orders and count a win only when it
# survives the swap, a tie otherwise. Test the judge on padded copies of good answers. And prefer a
# judge from another model family than the one under test.
