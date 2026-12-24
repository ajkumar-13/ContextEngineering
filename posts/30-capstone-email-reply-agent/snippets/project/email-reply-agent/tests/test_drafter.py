import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from emailbot import draft as draft_module  # noqa: E402
from emailbot import llm, replies  # noqa: E402

THREAD = [{"from": "Ines <ines@riverhall.example>", "subject": "s", "body": "Hi."}]


class FakeCollection:
    """Remembers what it is asked, in place of the Chroma index."""

    def __init__(self):
        self.ids, self.metadatas, self.where = [], [], None

    def count(self):
        return 1

    def get(self, ids):
        return {"ids": [i for i in ids if i in self.ids]}

    def add(self, ids, **columns):
        assert all(len(c) == len(ids) for c in columns.values())
        self.ids += ids
        self.metadatas += columns["metadatas"]

    def query(self, *, where, **kwargs):
        self.where = where
        return {"ids": [[]], "documents": [[]], "metadatas": [[]]}


def test_a_cut_off_reply_is_no_answer(monkeypatch):
    # the text happens to be complete JSON, so only the stop reason tells
    reply = SimpleNamespace(stop_reason="max_tokens", content=[SimpleNamespace(type="text", text='{"draft": "Yes"}')])
    client = SimpleNamespace(messages=SimpleNamespace(create=lambda **k: reply))
    monkeypatch.setattr(llm, "_client", client)
    with pytest.raises(llm.NoAnswer):
        llm.chat("s", "u", model="m", schema={}, max_tokens=1)


@pytest.mark.parametrize("error", [llm.NoAnswer("max_tokens"), json.JSONDecodeError("cut off", "", 0)])
def test_an_unfinished_draft_is_no_draft(monkeypatch, error):
    def no_answer(*args, **kwargs):
        raise error

    monkeypatch.setattr(draft_module, "recall_recipient", lambda r: "")
    monkeypatch.setattr(draft_module, "retrieve_prior_replies", lambda *a, **k: [])
    monkeypatch.setattr(draft_module, "chat", no_answer)
    out = draft_module.draft(THREAD)
    assert out["draft"] is None and out["needs_attention"]


def test_memory_and_search_get_the_bare_address(monkeypatch):
    asked = []
    monkeypatch.setattr(draft_module, "recall_recipient", lambda r: asked.append(r) or "")
    monkeypatch.setattr(draft_module, "retrieve_prior_replies", lambda q, *, recipient, k: asked.append(recipient) or [])
    monkeypatch.setattr(draft_module, "chat", lambda *a, **k: {})
    draft_module.draft(THREAD)
    assert asked == ["ines@riverhall.example"] * 2


def test_search_is_limited_to_the_recipient(monkeypatch):
    coll = FakeCollection()
    monkeypatch.setattr(replies, "COLL", lambda: coll)
    monkeypatch.setattr(replies, "_vo", lambda: None)
    for recipient in ("Ines@riverhall.example", ""):   # an empty address must not open every customer's replies
        replies.retrieve_prior_replies("When?", recipient=recipient)
        assert coll.where == {"recipient": recipient.lower()}


def test_the_index_keeps_the_recipient_and_a_stable_id(monkeypatch, tmp_path):
    coll = FakeCollection()
    monkeypatch.setattr(replies, "COLL", lambda: coll)
    monkeypatch.setattr(replies, "_vo", lambda: None)
    (tmp_path / "2026-01-01__Ines@riverhall.example__autumn_series.txt").write_text("Hi.", encoding="utf-8")
    replies.index_sent_folder(tmp_path)
    assert coll.metadatas == [{"recipient": "ines@riverhall.example", "subject": "autumn series"}]
    # fixed values: Python's own hash() would give others in the next process
    assert coll.ids == ["1bca798b54a50787"] and replies._embed(["piano"])[0].index(1.0) == 45


def test_a_large_sent_folder_is_indexed_in_batches(monkeypatch, tmp_path):
    coll, sizes = FakeCollection(), []
    monkeypatch.setattr(replies, "COLL", lambda: coll)
    monkeypatch.setattr(replies, "_embed", lambda texts: sizes.append(len(texts)) or [[0.0]] * len(texts))
    for i in range(1001):
        (tmp_path / f"2026-01-01__x@y.com__{i}.txt").write_text("Hi.", encoding="utf-8")
    assert replies.index_sent_folder(tmp_path) == 1001
    assert sum(sizes) == len(set(coll.ids)) == 1001 and max(sizes) <= 1000
    assert replies.index_sent_folder(tmp_path) == 0   # the second run finds nothing new
