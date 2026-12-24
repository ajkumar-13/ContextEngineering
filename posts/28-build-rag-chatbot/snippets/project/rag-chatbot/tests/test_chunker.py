from rag.ingest import CHUNK_OVERLAP, CHUNK_TARGET, chunk, split_sentences

LONG = " ".join(f"Sentence number {i}." for i in range(400))


def test_no_chunk_is_longer_than_the_target():
    chunks = chunk(LONG)
    assert len(chunks) >= 2
    assert all(len(c.split()) <= CHUNK_TARGET for c in chunks)


def test_each_chunk_starts_with_the_end_of_the_last():
    chunks = chunk(LONG)
    for last, following in zip(chunks, chunks[1:]):
        first = split_sentences(following)[0]
        shared = last[last.index(first):]
        assert following.startswith(shared)
        assert len(shared.split()) >= CHUNK_OVERLAP


def test_an_overlap_that_does_not_fit_is_left_out():
    sentences = [" ".join([word] * 450) + "." for word in ("a", "b", "c", "d")]
    assert chunk(" ".join(sentences)) == sentences


def test_a_list_without_full_stops_is_cut_at_its_lines():
    chunks = chunk("\n".join(f"- item {i}" for i in range(1000)))
    assert all(len(c.split()) <= CHUNK_TARGET and c.startswith("- item") for c in chunks)
    assert "- item 999" in chunks[-1]


def test_one_endless_line_is_cut_too():
    lengths = [len(c.split()) for c in chunk("word " * 1200)]
    assert max(lengths) <= CHUNK_TARGET
    assert sum(lengths) == 1200    # nothing is lost


def test_chunker_handles_short_text():
    assert chunk("Just one sentence here.") == ["Just one sentence here."]


def test_chunker_handles_empty():
    assert chunk("") == []
