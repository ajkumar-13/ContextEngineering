"""The offline lane: chunk, write a header, embed, and store in Chroma.

A chunk is recognised by its file name, index and text, so ingesting an unchanged
file again does nothing.
"""
from __future__ import annotations

import hashlib
import os
import re
import sys
from pathlib import Path

import voyageai

from .llm import small_llm

CHUNK_TARGET = 500
CHUNK_OVERLAP = 80
EMBED_BATCH = 500    # Voyage AI takes at most 1,000 texts in one request
CHUNK_HEADER_PROMPT = (Path(__file__).resolve().parents[2] / "prompts" / "chunk_header.md").read_text(encoding="utf-8")

_coll = None
_voyage = None


def COLL():
    """The Chroma collection, opened on first use so importing needs no store on disk."""
    global _coll
    if _coll is None:
        import chromadb    # here, because it is slow to load and the tests do without it
        client = chromadb.PersistentClient(path=os.environ.get("RAG_CHROMA_PATH", ".chroma"))
        _coll = client.get_or_create_collection("docs")
    return _coll


def _vo():
    """The Voyage client, built on first use so importing needs no API key."""
    global _voyage
    if _voyage is None:
        _voyage = voyageai.Client()
    return _voyage


def split_sentences(text: str) -> list[str]:
    """Split after . ! and ?. What is still too long for a chunk, such as a list, is cut at its line breaks."""
    pieces: list[str] = []
    for s in re.split(r"(?<=[.!?])\s+", text.strip()):
        if len(s.split()) <= CHUNK_TARGET:
            pieces.append(s)
            continue
        for line in s.splitlines():
            words = line.split()    # one line can be too long as well
            pieces += [" ".join(words[i:i + CHUNK_TARGET]) for i in range(0, len(words), CHUNK_TARGET)]
    return [p for p in pieces if p]


def chunk(text: str) -> list[str]:
    sentences = split_sentences(text)
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for s in sentences:
        s_len = len(s.split())
        if current_len + s_len > CHUNK_TARGET and current:
            chunks.append(" ".join(current))
            overlap: list[str] = []
            tail_len = 0
            for t in reversed(current):
                t_len = len(t.split())
                if tail_len >= CHUNK_OVERLAP or tail_len + t_len + s_len > CHUNK_TARGET:
                    break    # enough overlap, or no room for more
                overlap.insert(0, t)
                tail_len += t_len
            current, current_len = overlap, tail_len
        current.append(s)
        current_len += s_len
    if current:
        chunks.append(" ".join(current))
    return chunks


def contextual_header(doc_title: str, chunk_text: str) -> str:
    return small_llm(CHUNK_HEADER_PROMPT.format(title=doc_title, chunk=chunk_text)).strip()


def _chunk_id(title: str, idx: int, text: str) -> str:
    return hashlib.sha256(f"{title}:{idx}:{text}".encode("utf-8")).hexdigest()[:16]


def ingest_path(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    title = path.stem
    chunks = chunk(text)
    if not chunks:
        return 0
    ids = [_chunk_id(title, i, c) for i, c in enumerate(chunks)]
    existing = set(COLL().get(ids=ids).get("ids") or [])
    new_pairs = [(i, c, cid) for i, (c, cid) in enumerate(zip(chunks, ids)) if cid not in existing]
    if not new_pairs:
        return 0
    docs: list[dict] = []
    for i, c, cid in new_pairs:
        header = contextual_header(title, c)
        full = f"[Document: {title}]\n[Summary: {header}]\n\n{c}"
        docs.append({"id": cid, "text": full, "title": title, "idx": i})
    for start in range(0, len(docs), EMBED_BATCH):
        batch = docs[start:start + EMBED_BATCH]
        embs = _vo().embed([d["text"] for d in batch], model=os.environ.get("RAG_EMBED_MODEL", "voyage-4-lite"), input_type="document").embeddings
        COLL().add(
            ids=[d["id"] for d in batch],
            embeddings=embs,
            documents=[d["text"] for d in batch],
            metadatas=[{"title": d["title"], "idx": d["idx"]} for d in batch],
        )
    return len(docs)


def ingest_directory(root: Path) -> None:
    total, skipped = 0, []
    for p in sorted(root.rglob("*")):
        if p.suffix.lower() in {".md", ".txt"} and p.is_file():
            try:
                n = ingest_path(p)
            except RuntimeError as err:    # the header model refused: the other files can still go in
                print(f"  ! {p.name}: {err}")
                skipped.append(p.name)
                continue
            print(f"  + {p.name}: {n} new chunks")
            total += n
    print(f"done. {total} new chunks indexed.")
    if skipped:
        raise SystemExit(f"not indexed: {', '.join(skipped)}")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/corpus")
    if not target.exists():
        raise SystemExit(f"corpus path not found: {target}")
    ingest_directory(target)
