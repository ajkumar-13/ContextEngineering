from pathlib import Path
from types import SimpleNamespace

import pytest
from dotenv import dotenv_values

from rag import retrieve
from rag.retrieve import bm25_ranking, hybrid, rrf_merge


@pytest.fixture
def index(monkeypatch):
    """Fill the index with {id: text}. The stand-in for the dense search always finds the ids in `dense`."""
    def fill(texts: dict, dense: list = ()):
        stored = {"ids": list(texts), "documents": list(texts.values()), "metadatas": [{"title": i} for i in texts]}
        coll = SimpleNamespace(get=lambda include: stored, query=lambda **_: {"ids": [list(dense)]})
        monkeypatch.setattr(retrieve, "COLL", lambda: coll)
        retrieve.reset_caches()

    vectors = SimpleNamespace(embeddings=[[0.0]])
    monkeypatch.setattr(retrieve, "_vo", lambda: SimpleNamespace(embed=lambda *_, **__: vectors))
    yield fill
    retrieve.reset_caches()


def test_rrf_merge_prefers_consistently_top_items():
    a = ["x", "y", "z"]
    b = ["y", "x", "z"]
    merged = rrf_merge([a, b])
    # 'x' is at ranks 0 and 1, 'y' at 1 and 0: they tie, and both beat 'z'.
    assert merged[-1] == "z"
    assert set(merged[:2]) == {"x", "y"}


def test_rrf_merge_uses_the_rank():
    # The two first places come before the two second places.
    assert rrf_merge([["a", "b"], ["c", "d"]]) == ["a", "c", "b", "d"]


def test_a_word_that_is_in_every_chunk_does_not_count_against_it(index):
    index({"hire": "the deposit for the violin", "repairs": "the bow and the case of the violin"})
    assert bm25_ranking("the bow") == ["repairs", "hire"]


def test_a_chunk_without_a_word_of_the_question_gets_no_points(index):
    index({"c1": "strings", "c2": "rosin", "c3": "cases", "c4": "a bow"}, dense=["c4", "c3", "c2"])
    assert bm25_ranking("bow") == ["c4"]
    assert [h["id"] for h in hybrid("bow")] == ["c4", "c3", "c2"]


def test_words_outside_ascii_are_found(index):
    index({"de": "Die Größe der Geige", "gr": "gr e", "ru": "Новая скрипка"})
    assert bm25_ranking("größe") == ["de"]
    assert bm25_ranking("скрипка") == ["ru"]


def test_markdown_underscores_are_not_part_of_a_word(index):
    index({"terms": "About _refunds_ and __deposits__"})
    assert bm25_ranking("refunds") == bm25_ranking("deposits") == ["terms"]


def test_a_question_before_the_first_ingest_says_what_to_do(index):
    index({})
    with pytest.raises(RuntimeError, match="run rag.ingest first"):
        hybrid("bow")


def test_without_a_key_the_re_ranker_is_skipped(monkeypatch):
    def no_client():
        raise AssertionError("Cohere was called")

    monkeypatch.delenv("COHERE_API_KEY", raising=False)
    monkeypatch.setattr(retrieve, "_co", no_client)
    assert retrieve.rerank("bow", [{"id": "c1"}, {"id": "c2"}, {"id": "c3"}], k=2) == [{"id": "c1"}, {"id": "c2"}]


def test_the_example_settings_leave_the_re_ranker_off():
    example = Path(__file__).resolve().parents[1] / ".env.example"
    assert not dotenv_values(example).get("COHERE_API_KEY")
