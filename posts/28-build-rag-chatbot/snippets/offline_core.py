"""The parts of the chatbot that need no key, no vector store and no model, run on the workshop's two pages.

The script reads the source files of the build and executes single functions from them, exactly as written:
the chunker, the ingest of one page, the fusion, the re-ranker's guard and the packing. Where such a function
calls a provider or the vector store, a small stand-in answers.

Look at part 3. The page about hire is edited once and ingested again, and the index then holds two versions
of it. A new embedding model, by contrast, stores nothing at all.

Tokens are counted with tiktoken's o200k_base, an encoding of OpenAI. The models of Anthropic and Voyage AI
count with tokenisers of their own, so take these numbers as a size and not as a bill.
"""
import ast
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import tiktoken

COMP = Path(__file__).resolve().parent / "project" / "rag-chatbot"
SRC = COMP / "src" / "rag"
PAGES = {f.stem: f.read_text(encoding="utf-8") for f in sorted((COMP / "data" / "corpus").glob("*.md"))}
ENC = tiktoken.get_encoding("o200k_base")


def tokens(text: str) -> int:
    return len(ENC.encode(text))


def load(module: str, names: set[str], **stand_ins) -> dict:
    """Execute only the named top-level functions and constants of one source file."""
    tree = ast.parse((SRC / module).read_text(encoding="utf-8"))
    keep = [n for n in tree.body
            if (isinstance(n, ast.FunctionDef) and n.name in names)
            or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
    assert {getattr(n, "name", None) or n.targets[0].id for n in keep} == names, module
    future = ast.parse("from __future__ import annotations").body    # type hints stay unevaluated
    space = {"re": re, "hashlib": hashlib, "defaultdict": defaultdict, **stand_ins}
    exec(compile(ast.Module(body=future + keep, type_ignores=[]), str(SRC / module), "exec"), space)
    return space


# Stand-ins: a collection that only remembers, an embedder that returns empty vectors, a header that says nothing.
class Collection:
    def __init__(self):
        self.records = {}

    def get(self, ids):
        return {"ids": [i for i in ids if i in self.records]}

    def add(self, ids, embeddings, documents, metadatas):
        self.records.update(zip(ids, documents))


HEADER = "<one sentence from the header model>"
store, env, cohere_calls = Collection(), {}, []
embedder = SimpleNamespace(embed=lambda texts, model, input_type: SimpleNamespace(embeddings=[[] for _ in texts]))

ing = load("ingest.py", {"CHUNK_TARGET", "CHUNK_OVERLAP", "EMBED_BATCH", "split_sentences", "chunk", "_chunk_id", "ingest_path"},
           COLL=lambda: store, _vo=lambda: embedder, os=SimpleNamespace(environ=env),
           contextual_header=lambda title, text: HEADER)
ret = load("retrieve.py", {"rrf_merge", "rerank"}, os=SimpleNamespace(environ=env),
           _co=lambda: cohere_calls.append("built"))
SYSTEM = (COMP / "prompts" / "system.md").read_text(encoding="utf-8")    # as prompt.py reads it
prm = load("prompt.py", {"pack"}, SYSTEM=SYSTEM)
chunk, rrf_merge, pack = ing["chunk"], ret["rrf_merge"], prm["pack"]

print("1. Size of the build")
total = 0
for f in sorted(SRC.glob("*.py")):
    n = len(f.read_text(encoding="utf-8").splitlines())
    total += n
    print(f"   {f.name:<12} {n:>4} lines")
print(f"   {'src/rag':<12} {total:>4} lines of Python")

print("\n2. Chunking (ingest.py)")
print(f"   CHUNK_TARGET = {ing['CHUNK_TARGET']}, CHUNK_OVERLAP = {ing['CHUNK_OVERLAP']}, both counted in words")
n_words = n_tokens = 0
for title, text in PAGES.items():
    n_words, n_tokens = n_words + len(text.split()), n_tokens + tokens(text)
    print(f"   {title + '.md':<11} {len(text.split()):>3} words, {tokens(text):>3} tokens -> {len(chunk(text))} chunk")
ratio = n_tokens / n_words
print(f"   both pages: {n_words} words, {n_tokens} tokens, {ratio:.2f} tokens per word; "
      f"500 such words are about {round(500 * ratio, -1):.0f} tokens")
long_text = " ".join(f"Sentence number {i}." for i in range(400))    # the text of the chunker's own test
cs = chunk(long_text)
shared = []
for a, b in zip(cs, cs[1:]):
    sa, sb = ing["split_sentences"](a), ing["split_sentences"](b)
    k = max(i for i in range(1, min(len(sa), len(sb)) + 1) if sa[-i:] == sb[:i])
    shared.append(sum(len(s.split()) for s in sb[:k]))
print(f"   test text, {len(long_text.split())} words -> {len(cs)} chunks of {[len(c.split()) for c in cs]} words")
print(f"   words repeated from the previous chunk: {shared}")

print("\n3. The hire page, edited once (ingest_path)")
NOW = PAGES["hire"]
RULE = NOW[NOW.index("A child who"):NOW.index("Broken strings")]
BEFORE = NOW.replace(RULE, "A swap to a larger size is free at any time.\n\n")


def ingest(text: str) -> int:
    return ing["ingest_path"](SimpleNamespace(stem="hire", read_text=lambda encoding: text))


print(f"   the old page:                    {ingest(BEFORE)} new chunk,  {len(store.records)} in the index")
print(f"   the old page again:              {ingest(BEFORE)} new chunks, {len(store.records)} in the index")
print(f"   the edited page:                 {ingest(NOW)} new chunk,  {len(store.records)} in the index")
for doc in store.records.values():
    line = next(s for s in ing["split_sentences"](doc) if "swap" in s or "exchange costs" in s)
    print(f"      {doc.splitlines()[0]} ... {' '.join(line.split())}")
env["RAG_EMBED_MODEL"] = "another-model"
print(f"   the same page, another model:    {ingest(NOW)} new chunks, {len(store.records)} in the index")

print("\n4. Fusion and re-ranking (retrieve.py)")
a, b = ["x", "y", "z"], ["y", "x", "z"]
merged = rrf_merge([a, b])
score = {d: sum(1 / (60 + r.index(d)) for r in (a, b)) for d in merged}
print(f"   rrf_merge({a}, {b}) -> {merged}")
print("   scores: " + ", ".join(f"{d} {score[d]:.6f}" for d in merged) + "  (x and y tie)")
print(f"   first place adds 1/(60 + 0) = {1 / 60:.6f}; counted from 1 it would add 1/61 = {1 / 61:.6f}")
same = all(1 / (60 + r) == 1 / (59 + (r + 1)) for r in range(50))
print(f"   ranks from 0 with k = 60 score like ranks from 1 with k = 59: {same}")
hits = [{"id": f"c{i}", "text": f"chunk ranked {i}", "meta": {"title": f"rank{i}"}} for i in range(1, 9)]
env["CO_API_KEY"] = "set"
kept = ret["rerank"]("q", hits)
print(f"   key set only as CO_API_KEY: rerank keeps the fused order {[h['id'] for h in kept]}, "
      f"Cohere clients built: {len(cohere_calls)}")

print("\n5. Packing (prompt.py)")
RANK = re.compile(r"\[rank(\d)\]")
msgs = pack("q", hits[:5])
print(f"   five hits in rank order 1 to 5 are packed as: {', '.join(RANK.findall(msgs[1]['content']))}")
print(f"   two hits are packed as: {', '.join(RANK.findall(pack('q', hits[:2])[1]['content']))}")
print(f"   messages: {[m['role'] for m in msgs]}")
blocks = re.findall(r"^# (.+)$", SYSTEM, flags=re.M)
print(f"   system prompt blocks: {blocks}; {len(SYSTEM.split())} words, {tokens(SYSTEM)} tokens")
corpus_hits = [{"id": t, "text": f"[Document: {t}]\n[Summary: {HEADER}]\n\n{chunk(text)[0]}", "meta": {"title": t}}
               for t, text in PAGES.items()]                             # the stored text, as ingest.py builds it
user = pack("How soon is a hire deposit returned?", corpus_hits)[1]["content"]
print(f"   both pages packed: user message {tokens(user)} tokens; its first and last lines:")
lines = [line for line in user.splitlines() if line.strip()]
for line in lines[:2] + ["..."] + lines[-1:]:
    print(f"     {line}")

print("\n6. The golden set (tests/fixtures.json)")
for fx in json.loads((COMP / "tests" / "fixtures.json").read_text(encoding="utf-8")):
    print(f"   {fx['question']}")
