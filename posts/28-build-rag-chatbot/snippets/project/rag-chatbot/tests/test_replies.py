"""What happens when a model does not finish its reply."""
from types import SimpleNamespace

import pytest

from rag import chat, ingest
from rag.llm import _text


def reply(stop_reason):
    return SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text="Yes.")])


def test_only_a_finished_reply_is_an_answer():
    assert _text(reply("end_turn")) == "Yes."
    for stop_reason in ("max_tokens", "refusal"):
        with pytest.raises(RuntimeError, match=stop_reason):
            _text(reply(stop_reason))


def test_the_chat_goes_on_after_a_failed_reply(monkeypatch, capsys):
    def answer(question):
        if question == "first":
            raise RuntimeError("cut off")
        return {"answer": "Three days.", "sources": []}

    typed = iter(["first", "second", ""])
    monkeypatch.setattr("builtins.input", lambda prompt: next(typed))
    monkeypatch.setattr(chat, "answer", answer)
    chat.main()
    out = capsys.readouterr().out
    assert "no answer: cut off" in out and "Three days." in out


def test_one_refused_header_does_not_stop_the_other_files(monkeypatch, tmp_path):
    def ingest_path(path):
        if path.stem == "a":
            raise RuntimeError("refusal")
        done.append(path.stem)
        return 1

    done = []
    for name in ("a.md", "b.md"):
        (tmp_path / name).write_text("Text.", encoding="utf-8")
    monkeypatch.setattr(ingest, "ingest_path", ingest_path)
    with pytest.raises(SystemExit, match="not indexed: a.md"):
        ingest.ingest_directory(tmp_path)
    assert done == ["b"]
