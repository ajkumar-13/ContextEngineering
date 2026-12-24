import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from emailbot import triage as triage_module  # noqa: E402
from emailbot.llm import NoAnswer  # noqa: E402
from emailbot.triage import VALID_BUCKETS, triage  # noqa: E402

THREAD = [{"from": "x@y.com", "subject": "s", "body": "Hi."}]


def test_valid_buckets_are_the_four_documented():
    assert VALID_BUCKETS == {
        "reply_needed", "info_only", "promotional", "automated_no_reply",
    }


@pytest.mark.parametrize("error", [NoAnswer("refusal"), json.JSONDecodeError("cut off", "", 0)])
def test_an_unfinished_reply_counts_as_reply_needed(monkeypatch, error):
    def no_answer(*args, **kwargs):
        raise error

    monkeypatch.setattr(triage_module, "chat", no_answer)
    assert triage(THREAD)["bucket"] == "reply_needed"


@pytest.mark.parametrize("answer, bucket", [("Promotional", "promotional"), ("other", "reply_needed")])
def test_capitals_do_not_matter_and_an_unknown_bucket_needs_a_reply(monkeypatch, answer, bucket):
    monkeypatch.setattr(triage_module, "chat", lambda *a, **k: {"bucket": answer, "reason": "", "confidence": 0.9})
    assert triage(THREAD)["bucket"] == bucket
