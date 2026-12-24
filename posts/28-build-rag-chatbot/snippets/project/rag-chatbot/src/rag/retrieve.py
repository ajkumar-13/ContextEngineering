"""The search of the online lane: dense and BM25 candidates, fused by rank, then re-ranked.

These are two of the four levers of post 09. Packing, the last one, is in prompt.py.
"""
from __future__ import annotations

import os
import re
from collections import defaultdict
from functools import lru_cache

import cohere
import voyageai
from rank_bm25 import BM25Plus

from .ingest import COLL

_voyage = None
_cohere = None
_TOKEN_RE = re.compile(r"[^\W_]+")    # letters and digits, without the underscore


def _vo():
    """The Voyage client, built on first use so importing needs no API key."""
    global _voyage
    if _voyage is None:
        _voyage = voyageai.Client()
    return _voyage


def _co():
    """The Cohere client, built on first use so importing needs no API key."""
    global _cohere
    if _cohere is None:
        _cohere = cohere.ClientV2()
    return _cohere


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text)]


@lru_cache(maxsize=1)
def _all_docs() -> tuple[list[str], list[str], list[dict]]:
    got = COLL().get(include=["documents", "metadatas"])
    if not got["ids"]:
        raise RuntimeError("the index is empty: run rag.ingest first, from the same folder")
    return got["ids"], got["documents"], got["metadatas"]


@lru_cache(maxsize=1)
def _bm25() -> BM25Plus:
    # In a small index, BM25Okapi can give a common word a negative weight. In BM25Plus every weight is positive.
    _, docs, _ = _all_docs()
    return BM25Plus([_tokenize(d) for d in docs])


def reset_caches() -> None:
    _all_docs.cache_clear()
    _bm25.cache_clear()


def rrf_merge(rankings: list[list[str]], *, k: int = 60) -> list[str]:
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, cid in enumerate(ranking):
            scores[cid] += 1.0 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)


def bm25_ranking(query: str, *, top_n: int = 50) -> list[str]:
    """Chunk ids, best first. A chunk that shares no word with the question gets no rank, and so no RRF points."""
    ids, _, _ = _all_docs()
    words, bm25 = _tokenize(query), _bm25()
    scored = [(cid, score) for cid, score, found in zip(ids, bm25.get_scores(words), bm25.doc_freqs)
              if any(w in found for w in words)]
    return [cid for cid, _ in sorted(scored, key=lambda p: p[1], reverse=True)[:top_n]]


def hybrid(query: str, *, top_n: int = 50) -> list[dict]:
    q_emb = _vo().embed([query], model=os.environ.get("RAG_EMBED_MODEL", "voyage-4-lite"), input_type="query").embeddings[0]
    dense = COLL().query(query_embeddings=[q_emb], n_results=top_n)
    dense_ids = dense["ids"][0]
    ids, docs, metas = _all_docs()
    fused = rrf_merge([dense_ids, bm25_ranking(query, top_n=top_n)])[:top_n]
    id_to_doc = dict(zip(ids, docs))
    id_to_meta = dict(zip(ids, metas))
    return [{"id": cid, "text": id_to_doc[cid], "meta": id_to_meta[cid]} for cid in fused if cid in id_to_doc]


def rerank(query: str, candidates: list[dict], *, k: int = 5) -> list[dict]:
    if not candidates:
        return []
    if not os.environ.get("COHERE_API_KEY"):
        return candidates[:k]
    resp = _co().rerank(
        model=os.environ.get("RAG_RERANK_MODEL", "rerank-v5.0-pro"),
        query=query,
        documents=[c["text"] for c in candidates],
        top_n=k,
    )
    return [candidates[r.index] for r in resp.results]


def retrieve(query: str, *, k: int = 5, top_n: int = 50) -> list[dict]:
    return rerank(query, hybrid(query, top_n=top_n), k=k)
