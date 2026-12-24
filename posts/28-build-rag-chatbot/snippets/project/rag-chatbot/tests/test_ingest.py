from types import SimpleNamespace

from rag import ingest


def test_a_long_file_is_embedded_in_batches(monkeypatch, tmp_path):
    requests, stored = [], {}

    def embed(texts, **_):
        requests.append(len(texts))
        return SimpleNamespace(embeddings=[[text] for text in texts])

    def add(ids, embeddings, documents, metadatas):
        assert embeddings == [[text] for text in documents]    # each vector stays with its own text
        stored.update(zip(ids, documents))

    monkeypatch.setattr(ingest, "chunk", lambda text: [f"chunk {i}" for i in range(1201)])
    monkeypatch.setattr(ingest, "contextual_header", lambda title, text: "A header.")
    monkeypatch.setattr(ingest, "_vo", lambda: SimpleNamespace(embed=embed))
    monkeypatch.setattr(ingest, "COLL", lambda: SimpleNamespace(get=lambda ids: {"ids": []}, add=add))
    page = tmp_path / "long.md"
    page.write_text("Text.", encoding="utf-8")
    assert ingest.ingest_path(page) == 1201
    assert requests == [500, 500, 201]
    assert len(stored) == 1201


def test_an_unchanged_file_is_not_stored_twice(monkeypatch, tmp_path):
    stored = []
    coll = SimpleNamespace(get=lambda ids: {"ids": [i for i in ids if i in stored]}, add=lambda ids, **_: stored.extend(ids))
    monkeypatch.setattr(ingest, "contextual_header", lambda title, text: "A header.")
    monkeypatch.setattr(ingest, "_vo", lambda: SimpleNamespace(embed=lambda *_, **__: SimpleNamespace(embeddings=[[0.0]])))
    monkeypatch.setattr(ingest, "COLL", lambda: coll)
    page = tmp_path / "page.md"
    page.write_text("One short page.", encoding="utf-8")
    assert [ingest.ingest_path(page), ingest.ingest_path(page)] == [1, 0]
    assert len(stored) == 1
