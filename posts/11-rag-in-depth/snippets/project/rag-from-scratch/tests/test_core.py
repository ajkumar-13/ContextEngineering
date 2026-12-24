"""Offline tests for the ragkit core. No network, no API key, stdlib + pytest only."""
from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from ragkit import BM25, chunk, read_corpus, rrf, split_sentences, tokenize
from ragkit.generate import answer, build_prompt
from ragkit.pack import bookend_pack


def test_split_sentences():
    s = split_sentences("One sentence. Two! Three? Trailing")
    assert s == ["One sentence.", "Two!", "Three?", "Trailing"]


def test_chunk_respects_target_and_overlaps():
    # 20 sentences of 5 words each = 100 words total.
    text = " ".join("aa bb cc dd ee." for _ in range(20))
    chunks = chunk(text, target_tokens=25, overlap_tokens=10)
    assert len(chunks) >= 2
    # no chunk materially exceeds the target (a chunk may end exactly at the target)
    assert all(c.n_tokens <= 25 for c in chunks)
    # consecutive chunks overlap: the next chunk starts before the previous one ended
    assert chunks[1].start_sentence < chunks[0].start_sentence + len(chunks[0].text.split()) // 5


def test_chunk_never_drops_an_overlong_sentence():
    text = "word " * 40 + "."  # one 41-token sentence, bigger than the target
    chunks = chunk(text, target_tokens=10, overlap_tokens=3)
    assert len(chunks) == 1
    assert chunks[0].n_tokens == 41


def test_no_chunk_only_repeats_the_one_before():
    # The overlap (8 words) and the next sentence (20) do not fit together into 20 words.
    short, tail, long = "a " * 4 + "a.", "b " * 7 + "b.", "c " * 19 + "c."
    chunks = chunk(f"{short} {tail} {long}", target_tokens=20, overlap_tokens=8)
    assert [c.text for c in chunks] == [f"{short} {tail}", long]


def test_overlap_and_next_sentence_may_fill_a_chunk_exactly():
    chunks = chunk("a a a. b b b. c c c c c.", target_tokens=8, overlap_tokens=3)
    assert [c.text for c in chunks] == ["a a a. b b b.", "b b b. c c c c c."]
    assert [c.n_tokens for c in chunks] == [6, 8]


def test_chunk_defaults_to_500_words_with_an_overlap_of_75():
    first, second, *_ = chunk("word. " * 1200)
    assert (first.start_sentence, first.n_tokens) == (0, 500)
    assert (second.start_sentence, second.n_tokens) == (425, 500)


def test_chunk_refuses_sizes_that_cannot_work():
    for target, overlap, name in [(0, 0, "target"), (10, 10, "overlap"), (10, -1, "overlap")]:
        with pytest.raises(ValueError, match=f"^{name}_tokens"):
            chunk("One. Two.", target_tokens=target, overlap_tokens=overlap)


def test_read_corpus_keeps_the_source_of_each_text(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.md").write_text("Größe", encoding="utf-8")
    (tmp_path / "b.txt").write_text("two", encoding="utf-8")
    (tmp_path / "c.pdf").write_bytes(b"not read")
    docs = read_corpus(tmp_path)
    assert [d.text for d in docs] == ["Größe", "two"]
    assert docs[0].source == str(tmp_path / "sub" / "a.md")


def test_tokenize_keeps_german_and_russian_words_whole():
    assert tokenize("Die Größe: 4 cm") == ["die", "größe", "4", "cm"]
    assert BM25(["возврат денег", "delivery"]).search("Возврат")[0][0] == 0


def test_tokenize_splits_at_the_underscore():
    assert tokenize("_refunds_ by order_id") == ["refunds", "by", "order", "id"]


def test_bm25_ranks_the_relevant_doc_first():
    docs = [
        "the cat sat on the mat",
        "reciprocal rank fusion merges ranked lists",
        "bm25 is a lexical retrieval baseline for keyword search",
    ]
    idx = BM25(docs)
    hits = idx.search("keyword retrieval baseline", top_k=3)
    assert hits[0][0] == 2  # the bm25 doc wins
    assert hits[0][1] > 0
    assert len(hits) == 1  # documents that share no word with the query are left out


def test_bm25_weighs_rarity_repetition_and_length():
    everywhere = BM25(["red apple", "red pear"])
    assert everywhere.score("red", 0) > 0  # a word in every document never counts against one
    assert everywhere.score("apple", 0) > everywhere.score("red", 0)  # the rarer word counts more
    assert [i for i, _ in everywhere.search("red apple")] == [0, 1]  # best first
    assert len(everywhere.search("red", top_k=1)) == 1
    once, twice, many, long = 0, 1, 2, 3
    idx = BM25(["tide x x x", "tide tide x x", "tide tide tide x", "tide" + " x" * 9])
    gains = [idx.score("tide", twice) - idx.score("tide", once), idx.score("tide", many) - idx.score("tide", twice)]
    assert gains[0] > gains[1] > 0  # each repetition adds less than the one before
    assert idx.score("tide", once) > idx.score("tide", long)  # one match in a long text counts less


def test_rrf_fuses_known_lists():
    dense = ["a", "b", "c"]
    lexical = ["b", "a", "d"]
    fused = rrf([dense, lexical], k=60)
    ids = [item for item, _ in fused]
    # 'b' is rank 2 then rank 1; 'a' is rank 1 then rank 2 -> 'a' and 'b' tie on score.
    # 'a' appears first overall, so the deterministic tie-break puts it ahead.
    assert ids[0] == "a"
    assert ids[1] == "b"
    assert set(ids) == {"a", "b", "c", "d"}


def test_rrf_uses_the_formula():
    fused = rrf([["a", "b"], ["b"]])  # k is 60 by default
    assert fused == [("b", pytest.approx(1 / 62 + 1 / 61)), ("a", pytest.approx(1 / 61))]
    with pytest.raises(ValueError):
        rrf([["a"]], k=0)


def test_rrf_rewards_agreement():
    # An item ranked highly by BOTH lists should beat an item ranked highly by one.
    fused = dict(rrf([["x", "y"], ["x", "z"]], k=60))
    assert fused["x"] > fused["y"]
    assert fused["x"] > fused["z"]


def test_bookend_pack_positions_the_two_strongest():
    packed = bookend_pack(["best", "second", "c", "d"])
    assert packed[0] == "best"
    assert packed[-1] == "second"
    assert packed[1:-1] == ["c", "d"]
    assert bookend_pack(["best"]) == ["best"]
    assert bookend_pack(["best", "second"]) == ["best", "second"]


def test_split_sentences_keeps_text_around_inner_full_stops():
    text = "Standard delivery costs 4.95 dollars. See example.com for more. Done"
    assert split_sentences(text) == ["Standard delivery costs 4.95 dollars.", "See example.com for more.", "Done"]
    assert " ".join(split_sentences(text)).split() == text.split()


def test_prompt_names_the_source_of_each_chunk():
    prompt = build_prompt("How long?", [("refunds.md", "30 days."), ("costs.md", "5 dollars.")])
    assert "[refunds.md]\n30 days." in prompt and "[costs.md]\n5 dollars." in prompt
    assert prompt.endswith("Question: How long?")


def test_answer_needs_a_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        answer("How long?", [("refunds.md", "30 days.")])


@pytest.mark.parametrize("stop_reason", ["end_turn", "max_tokens", "refusal"])
def test_answer_accepts_only_a_finished_reply(monkeypatch, stop_reason):
    reply = SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text="30 days")])
    client = SimpleNamespace(messages=SimpleNamespace(create=lambda **request: reply))
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=lambda: client))  # no real call
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-key")
    if stop_reason == "end_turn":
        assert answer("How long?", [("refunds.md", "30 days.")]) == "30 days"
    else:
        with pytest.raises(RuntimeError, match=stop_reason):
            answer("How long?", [("refunds.md", "30 days.")])
