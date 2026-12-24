import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from emailbot import triage as triage_module  # noqa: E402
from emailbot.llm import NoAnswer  # noqa: E402
from emailbot.triage import VALID_BUCKETS, triage  # noqa: E402

THREAD = [{"from": "x@y.com", "subject": "s", "body": "Hi."}]


def test_valid_buckets_are_the_four_documented():
    assert VALID_BUCKETS == {
        "reply_needed", "info_only", "promotional", "automated_no_reply",
    }


def test_an_unfinished_reply_counts_as_reply_needed(monkeypatch):
    def no_answer(*args, **kwargs):
        raise NoAnswer("refusal")

    monkeypatch.setattr(triage_module, "chat", no_answer)
    assert triage(THREAD)["bucket"] == "reply_needed"


def test_capitals_in_a_bucket_do_not_matter(monkeypatch):
    monkeypatch.setattr(triage_module, "chat",
                        lambda *a, **k: {"bucket": "Promotional", "reason": "an advert", "confidence": 0.9})
    assert triage(THREAD)["bucket"] == "promotional"
