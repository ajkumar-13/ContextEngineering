# 28 - Build #1: RAG chatbot from scratch

> **TL;DR.** A chatbot for retrieval-augmented generation (RAG) fits into 381 lines of Python, and almost every function in it comes from an earlier post. In this post we read that program from the first file to its evaluation. It cites its sources, and its tests pass. It can also give a confident, neatly cited and wrong answer, and we look for the lines that let it.

![Three lanes. Offline, the rag.ingest module: corpus files, chunk, header, embed, Chroma. Online, answer(): dense and BM25 candidates, fused to top-50, re-ranked to top-5, packed, generated. Evaluation: fixtures, eval.py, four Ragas means, then a dashed gate that the build does not have.](diagrams/00-hero-build-rag-chatbot.svg)

*The offline lane writes the index. The online lane reads it for every question, and the evaluation sends fixed questions down the online lane.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **The index never forgets.** An edited page is stored beside its old version, and both carry the same citation tag.
- **A change of embedding model re-embeds nothing.** The chunk ids do not know the model, so every chunk counts as already stored.
- **Chunks are counted in words.** 500 words are about 650 tokens in one tokeniser and perhaps 900 in Claude's.
- **The header model never sees the document.** So Anthropic's published gains for contextual retrieval do not carry over to this build.
- **A key under another name switches the re-ranker off,** and nothing reports it.
- **The evaluation measures and never decides.** It has three questions, one of them answerable without any retrieval, and no gate.
- **None of this breaks a demo or a test.** We found each gap by reading the code against the post that it implements.

**Have ten minutes?** Read [Section 3](#3-ingestion-chunks-headers-and-an-index-that-skips) for the index, [Section 7](#7-evaluation-four-ragas-metrics-and-the-missing-gate) for the evaluation, and [the case file](#case-file-the-week-before-the-orchestra) to repair the bot yourself.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 09 - Select strategies](ctx-009), [Post 11 - RAG in depth](ctx-011), [Post 14 - The system prompt as software](ctx-014), [Post 20 - Evaluation](ctx-020).
>
> **Safe to skip?** Yes, if you have already built and run a RAG service with hybrid retrieval, re-ranking, cited answers and an evaluation gate.
>
> **After reading, you will be able to:**
>
> - Trace one question through the build's offline and online lanes, naming the module and function that runs each stage from ingest to cited answer.
> - Map each module of the build to the earlier post and section whose principle it implements, and spot where the code departs from it.
> - Read the packed prompt the build sends and name the layer each part fills, the bookend order of the chunks and the blocks of the system prompt.
> - Run the build's offline tests and core, and say what they prove and which steps need the Anthropic, Voyage AI, Cohere and OpenAI keys.
> - Harden a starter for real traffic: lazy clients, an index that drops stale chunks and re-embeds on a model change, a regression gate, the omitted extensions.

---

## 1. The question: how do the earlier posts compose into one chatbot?

A small violin workshop, which we invented, has put our chatbot on its website. A father writes: "My daughter needs a larger violin. Can we swap her half-size?" The answer comes at once: "Yes. A swap to a larger size is free at any time [hire]." On Saturday the two of them stand at the counter, and the swap costs 15 euros.

The maker opens the page about hire to see who wrote that. The sentence isn't there. It was taken out in June, when the page was rewritten and ingested again.

Nothing crashed, and all five tests of the program pass. So let's read it, and ask of each function which post it implements and where it falls short. The parts:

- sentence-aware chunks with overlap, and a model-written header for each ([post 11](ctx-011), Section 2);
- two searches, one by meaning (**dense**) and one by words (**BM25**, Best Matching 25), merged by reciprocal rank fusion, or **RRF** ([post 09](ctx-009), Section 3);
- re-ranking by a cross-encoder ([post 09](ctx-009), Section 4);
- bookend packing with citation tags ([post 09](ctx-009), Section 5);
- a system prompt in blocks ([post 14](ctx-014), Section 2);
- an evaluation with four Ragas metrics ([post 20](ctx-020), Section 5).

It serves one user, one question at a time. Streaming, logins and fine-tuning are out of scope. Conversation, memory and GraphRAG wait until Section 9.

---

## 2. Architecture and layout

The hero figure shows three lanes. **Offline**, the `rag.ingest` module cuts each file into chunks, asks a small model for a header, embeds the result and stores it in Chroma, a vector database that lives in a folder. **Online**, `answer(query)` finds candidates, re-ranks them, packs the best five and calls the generator. The **evaluation** sends fixed questions through `answer` and scores what comes back.

```text
rag-chatbot/
  data/corpus/       hire.md, repairs.md
  prompts/           system.md, chunk_header.md
  src/rag/           381 lines of Python
    ingest.py   120  chunk, contextual_header, ingest_path
    retrieve.py  97  hybrid, rrf_merge, rerank, retrieve
    eval.py      48  run: the four Ragas metrics
    llm.py       47  small_llm (headers), chat_llm (answers)
    chat.py      39  answer, and a prompt loop
    prompt.py    24  pack
    __init__.py   6  loads the keys from .env
  tests/             fixtures.json, test_chunker.py, test_retriever.py
```

All of it is in the [code panel](codebox). The five models are hosted, and an environment variable can replace each one. The evaluation also uses OpenAI's `text-embedding-3-small`, a name fixed in `eval.py`.

<details>
<summary>Show the five models and the libraries</summary>

| Job | Default | Provider's page, 24 December 2026 |
|---|---|---|
| Header | `claude-haiku-5-5` | [0.10 dollars per million input tokens, 0.50 for output](https://platform.claude.com/docs/en/about-claude/pricing), for prompts up to 100,000 tokens |
| Answer | `claude-sonnet-5-6` | 2 dollars for input, 10 for output |
| Embedding | `voyage-4-lite` | in the current [`voyage-4` family](https://docs.voyageai.com/docs/embeddings), 1,024 dimensions by default |
| Re-ranking | `rerank-v5.0-pro` | [listed](https://docs.cohere.com/docs/rerank) beside `rerank-v5.0-fast` and older versions |
| Judge | `gpt-6-luna` | [0.10 dollars for input, 0.50 for output](https://developers.openai.com/api/docs/models/gpt-6-luna) |

The project file declares `anthropic`, `voyageai`, `cohere`, `chromadb`, `rank-bm25` and `python-dotenv`, and for the evaluation `ragas`, `openai` and `datasets`. The tests need `pytest`.

</details>

---

## 3. Ingestion: chunks, headers and an index that skips

`ingest_path` in [`ingest.py`](codebox) takes one `.md` or `.txt` file through this lane.

### Chunks

`chunk` groups whole sentences until the next one would pass a target, and starts each new chunk with the tail of the last. That is [post 11](ctx-011)'s sentence-aware splitter, with `CHUNK_TARGET = 500` and `CHUNK_OVERLAP = 80`.

<details>
<summary>Show the splitter</summary>

```python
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
                tail_len += len(t.split())
                overlap.insert(0, t)
                if tail_len >= CHUNK_OVERLAP:
                    break
            current, current_len = overlap, tail_len
        current.append(s)
        current_len += s_len
    if current:
        chunks.append(" ".join(current))
    return chunks
```

</details>

The 1,200 words of its test become chunks of 498, 498 and 366 words, each repeating the last 81 words of the one before. The workshop's two pages have 86 words each and make one chunk each.

> **Watch out.** Those constants count words, because `chunk` measures with `len(s.split())`. Our pages take 1.30 tokens per word in OpenAI's `o200k_base` encoding, so 500 such words are about 650 tokens. At the 0.55 words per token that Anthropic gives for Claude ([post 04](ctx-004)), they would be about 900. Post 11 starts at 400 to 600 tokens. Put the unit into the name of a constant.

### Headers

Before a chunk is stored, Claude Haiku 5.5 writes one sentence about it. Title, sentence and chunk become one text, which is embedded, indexed for BM25, and later shown to the generator. So the header can help both searches and the answer.

It is a weaker form of Anthropic's ["Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval) (September 2024). There, the model reads the whole document with the chunk. The share of relevant chunks missing from the top 20 fell by 35% with contextual embeddings, by 49% with contextual BM25 added, and by 67% with re-ranking on top. Our `chunk_header.md` passes only the title and the chunk, so the model has to guess what surrounds it.

> **Watch out.** Do not quote the 35, 49 and 67 percent for this build. They belong to a method that shows the model the document. Whether this header helps at all, your own golden set has to show. The repair is post 11's: pass the whole document, and cache it.

### The index

Then `ingest_path` decides what is new:

```python
    ids = [_chunk_id(title, i, c) for i, c in enumerate(chunks)]
    existing = set(COLL().get(ids=ids).get("ids") or [])
    new_pairs = [(i, c, cid) for i, (c, cid) in enumerate(zip(chunks, ids)) if cid not in existing]
```

Only the new pairs get a header, a vector and a record.

The **chunk id** is a hash of the file name, the chunk's number and its text. So an unchanged file costs no model call the second time. That is half of the re-indexing in [post 10](ctx-010), Section 8.

> **Find the mistake.** The maker's nephew, who set the bot up, looks at June's log. It says `+ hire.md: 1 new chunks`. He reports: "The new page reached the index. So the old sentence must come from the model's own memory."

<details>
<summary>Show the mistake</summary>

**The log counts what was added, and not what was removed.** The edited text has a new hash, so it was stored as a new record. No line of the program ever deletes one, and the old sentence is still there. The model invented nothing. It read what it was given.

</details>

![Left, hire.md on disk, with one rule: the exchange costs 15 euros. Right, the index with two records, both titled hire: the old one says that a swap is free, the new one that the exchange costs 15 euros.](diagrams/03-edited-page.svg)

*The file has one rule, and the index has two. We ran this edit through `ingest_path`.*

[Post 11](ctx-011), Section 7, lists such old chunks as a cause of conflict.

The id has a second blind spot: the embedding model is not in it. Change `RAG_EMBED_MODEL`, ingest again, and every id is already there. Nothing is embedded, while each question now goes through the new model. If the two models differ in the number of dimensions, Chroma rejects the query. If they do not, the search compares vectors from two different spaces and gets worse without an error. (Voyage AI documents one exception: embeddings of its 4 series "are compatible with each other".)

> **Tip.** One repair closes both gaps, the manifest of [post 10](ctx-010), Sections 7 and 8. For each document, record its hash, its chunk ids and the embedding model. When one of them changes, delete the old chunks and embed the new ones.

---

## 4. Retrieval: hybrid candidates, fusion and re-ranking

**Candidates.** `hybrid` in [`retrieve.py`](codebox) embeds the question and takes the 50 nearest chunks from Chroma. For BM25 it reads every stored chunk once, at the first question, and keeps the texts and their word index for as long as the process runs. BM25 adds its own top 50. The text of each hit, too, comes from this kept copy.

**Fusion.** `rrf_merge` joins the two rankings.

<details>
<summary>Show the code</summary>

```python
def rrf_merge(rankings: list[list[str]], *, k: int = 60) -> list[str]:
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, cid in enumerate(ranking):
            scores[cid] += 1.0 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)
```

</details>

This is [post 09](ctx-009)'s RRF with one difference. `enumerate` counts from 0, so a first place adds $1/60 \approx 0.016667$ and not $1/61 \approx 0.016393$. Every score is that of the usual formula with $k = 59$, and the authors of RRF found the choice of $k$ not critical. Ties keep the order of first appearance: in the build's own test, `x` is first and second, `y` is second and first, and both score 0.033060.

**Re-ranking.** The merged top 50 go to Cohere's hosted **cross-encoder**, a model that reads the question together with one candidate and judges how well they fit.

> **Predict first.** The father asked: "Can we swap her half-size?" The old chunk says "A swap to a larger size is free at any time." The new one says "A child who has outgrown an instrument can exchange it for the next size." Both are among the 50. Which one does the re-ranker probably put higher?
>
> - **A.** The new one, because it is the rule in force
> - **B.** The old one
> - **C.** Neither, because two versions of one page get the same score

<details>
<summary>Check your prediction</summary>

**B.** A re-ranker judges how well a text fits the question, and the old sentence answers it almost word for word. Nothing in either text says which rule is in force, so A asks for something that the model cannot see.

We tried the pair on a small open re-ranker, `ms-marco-MiniLM-L-6-v2`, and not on Cohere's model. The old text won. With a question that said "has outgrown", like the new text, the new one won. In this test the wording decided, and not the date.

Our index has only three chunks, so both versions should be packed, and the system prompt of Section 5 asks the model to report such a conflict. Why the father still read only one of them is a question for the case file. With more pages, the new version can also miss the top five.

</details>

`rerank` keeps five. It opens with a guard:

```python
    if not os.environ.get("COHERE_API_KEY"):
        return candidates[:k]
```

Without a key, you get the top five as fused, so the program also runs without Cohere.

> **Watch out.** Cohere's own library looks for `CO_API_KEY` first. Export the key under that name only, and this guard skips the re-ranking without a word. Accept both names, and log every skipped re-rank.

On our two pages you could not tell. Two chunks always fit into a top five, so re-ranking can only change their order. The 50 and the 5 are post 09's starting values, and your golden set should settle them.

One lever of post 09 is missing: the question is embedded as typed. So "And the second one?" would find nothing useful.

---

## 5. The packed prompt

`pack` in [`prompt.py`](codebox) builds what the generator will read:

![The system message, layer 01, holds system.md with its four blocks. The user message holds five chunks in the order 1, 3, 4, 5, 2 as layer 04, each opening with its bracketed title, and the Question line as layer 06. Layers 02, 03 and 05 are empty.](diagrams/02-packed-prompt.svg)

*Two messages, three of the six layers. The numbers in the boxes are ranks.*

**The order.** Five hits ranked 1 to 5 are packed as 1, 3, 4, 5, 2. This is the bookend layout: models use the start and the end of a long input more reliably than its middle ([Liu et al., 2023](https://arxiv.org/abs/2307.03172); [post 03](ctx-003), Section 5). With two hits, it is the order of the ranks.

<details>
<summary>Show the code</summary>

```python
def pack(query: str, hits: list[dict]) -> list[dict]:
    """Bookend layout: best chunk first, second-best last, rest in middle."""
    if not hits:
        ordered: list[dict] = []
    elif len(hits) == 1:
        ordered = hits
    else:
        ordered = [hits[0]] + hits[2:] + [hits[1]]
    sources_block = "\n\n".join(
        f"[{h['meta']['title']}] {h['text']}" for h in ordered
    )
    user = f"Sources:\n\n{sources_block}\n\nQuestion: {query}"
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": user},
    ]
```

</details>

**The layers.** The system message is layer 01. The user message carries two: the sources are layer 04, retrieved chunks, and the question is layer 06, the user instruction, last as in [post 02](ctx-002). Layers 02, 03 and 05 are empty: no tools, no memory, no history.

**The system prompt** is a file, `system.md`. Two of its four blocks matter most here:

```text
# Rules
- Use only the sources below. If the answer is not in them, say
  "I could not find that in the provided sources."
- Cite the source in [brackets] after every claim, e.g. [repairs].
- If sources disagree, surface the disagreement and cite both.
- Refuse anything outside the workshop's hire, repairs and sales.

# Knowledge
- The workshop makes, repairs and hires out violins, violas and cellos.
- Repairs over 200 euros need the approval of the master maker.
```

The first three rules are the trio of [post 11](ctx-011), Section 5. Identity and Format are the other two blocks. The fifth of [post 14](ctx-014), tool-use guidance, is missing on purpose, because there are no tools.

**Citations.** Each source opens with its title, `[hire]`, and the prompt asks for that tag after every claim. The build never checks whether the answer has one. [Post 20](ctx-020)'s citation validity, which asks whether the cited source was retrieved, would be a few lines.

> **Watch out.** That check would have passed the father's answer. Both versions of the page are called `[hire]`, so the tag says which page to open and not which version was read. A date in the tag would show the difference.

**Caching.** The system prompt comes first and never changes, as [post 05](ctx-005), Section 4, asks. Still, nothing is cached. The build does not mark a prefix, and marking this one would change nothing: Claude Sonnet 5.6 caches from 512 tokens on, and our 128 words come to 172 tokens in `o200k_base`, or roughly 230 at Anthropic's words per token.

---

## 6. Generation: one call, no conversation

`answer` in [`chat.py`](codebox) joins the stages: it calls `retrieve`, `pack` and `chat_llm`, and returns the answer, the titles and ids of the sources, and the token usage.

`chat_llm` in [`llm.py`](codebox) sends the messages to Claude Sonnet 5.6. Three details belong to Anthropic's Messages API:

- **The system prompt is a parameter of its own.** `pack` returns it as a message, and `chat_llm` lifts it out. So another provider means changes in this one file.
- **There is no `temperature`.** Sonnet 5.6 answers a request that sets one with an error. So expect two runs to differ in wording.
- **`max_tokens` is 4,096 for an answer of at most 200 words,** because the model's thinking counts too. A reply that did not end by itself raises an error, so half an answer never reaches a customer.

> **Tip.** Log the packed messages and the ranked hits with every answer. Titles, ids and usage are only the start of a trace ([post 22](ctx-022)). With the packed text, the nephew would have seen the old sentence at once.

---

## 7. Evaluation: four Ragas metrics, and the missing gate

`run` in [`eval.py`](codebox) sends the three questions of `fixtures.json` through the bot and hands the results to Ragas. The loop:

```python
    for fx in fixtures:
        out = answer(fx["question"])
        ctxs = [h["text"] for h in retrieve(fx["question"], k=5)]
        rows.append({
            "question": fx["question"],
            "answer": out["answer"],
            "contexts": ctxs,
            "ground_truth": fx["answer"],
        })
```

> **Predict first.** How many times does one evaluation of the three questions ask Voyage AI to embed a question?
>
> - **A.** Three times
> - **B.** Four times, because the ground truths go along in one batch
> - **C.** Six times

<details>
<summary>Check your prediction</summary>

**C.** `answer` retrieves, and then the next line retrieves again to get the texts, so each question is embedded twice and re-ranked twice. Worse than the cost, the scored contexts come from another search than the answer did, and nothing guarantees that the two agree. The ground truths go only to Ragas. The repair: let `answer` return the texts of its hits.

</details>

Then four metrics are averaged: faithfulness, answer relevancy, context precision and context recall ([post 20](ctx-020), Section 5). The golden set has these questions:

1. Who has to approve a repair of 400 euros?
2. How soon is a hire deposit returned?
3. How long does it take to rehair a bow?

> **Predict first.** Suppose that the search breaks, and every question reaches Claude Sonnet 5.6 with no sources at all. How many of the three could still be answered correctly from the prompt?
>
> - **A.** One
> - **B.** None
> - **C.** All three, because a model of this size knows about violins

<details>
<summary>Check your prediction</summary>

**A.** The first. The Knowledge block of the system prompt says that repairs over 200 euros need the master maker. The model may still obey the first rule and say that it found nothing, but a right answer would not prove that the search works. The other two are this workshop's own numbers. C mixes up general knowledge with a house rule: a guess of three days may hit, and that is luck.

</details>

So a golden question must have its answer in the corpus and nowhere else in the prompt. And three are too few, because one case can move a mean by a third. Grow the set from real failures, and label each case by its answer phrase, never by a chunk id. The father's question is a good fourth.

### The judge

The scores come from a model too. Here it is OpenAI's `gpt-6-luna`, from another provider than the answers. That is a cheap precaution against self-preference ([post 20](ctx-020), Section 6), and no substitute for checking the judge against human labels.

> **Watch out.** Leave the judge out, and Ragas 0.4.4 picks `gpt-4o-mini`, a name written into its code. OpenAI will [switch that model off](https://developers.openai.com/api/docs/deprecations) on 14 January 2027. Name the judge, and pin the library.

<details>
<summary>Show four more details about Ragas</summary>

- The column names in the loop are the older ones. The current ones are `user_input`, `response`, `retrieved_contexts` and `reference`, and version 0.4.4 still converts the old.
- `evaluate()` still works in 0.4.4 and announces its own removal in a future version. The project pins `ragas` to 0.4.4 for that reason.
- Without an embedding model of its own, answer relevancy fails in 0.4.4: the error is logged, and the score is missing. That is why `eval.py` passes one.
- Pins matter below the library as well. Version 0.4.3 could no longer be imported once `langchain-community` 0.4 had dropped a module that it needed. Version 0.4.4 repairs that.

</details>

### The gate that is not there

`run` prints four means and compares them with nothing, so it can never say no. The missing step is [post 20](ctx-020)'s, Section 4: save the means of an approved run, and let CI (continuous integration, the checks on every proposed change) fail when a metric falls by more than its tolerance, 0.05 by default there. With three cases, any flipped answer jumps over that line. The gate needs the larger golden set first.

---

## 8. Deployment

**Secrets.** `.env.example` lists the four keys, the five model names and the Chroma folder. In production they come from the platform's secret store.

**A service.** One web route that returns `answer(query)` makes the script a service. Ingestion stays a job of its own, run when the corpus changes. Every client is **lazy**, built on first use, so the service and its health check start without any key. A missing one shows up at the first real call, so check the keys when you deploy.

**State.** The Chroma folder and the corpus need a disk that survives a restart, or a managed store. If you already run Postgres, `pgvector` saves you a moving part ([post 11](ctx-011), Section 3).

---

## 9. What the build leaves out, and what it teaches

In the terms of [post 07](ctx-007), this build does two of four operations. `ingest` is **write**: it saves the corpus outside the window. `retrieve` and `pack` are **select**. Nothing is **compressed**, because each packed chunk goes in whole and the bookend order only moves it. Nothing is **isolated**, because one window does all the work. What you could add:

- **Conversation.** Send recent turns as layer 05, and rewrite the question before `retrieve` ([post 09](ctx-009), Section 2). Once there is a history, summarise its older part when a budget fills up ([post 12](ctx-012), Sections 3 and 9).
- **Memory.** Render the rows of [post 16](ctx-016), Sections 3 and 9, as one block of layer 03.
- **Trust.** If others can write into the corpus, tag its chunks as `external` ([post 23](ctx-023), Section 5).
- **Traces.** One span for each retrieval and each model call ([post 22](ctx-022), Section 3).
- **Sub-agents.** For a task such as "draft a reply to this complaint", which returns only its result ([post 13](ctx-013), Section 2).
- **Routing.** A short document can go in whole, and a question about relations can go to GraphRAG ([post 17](ctx-017), Sections 3, 6 and 7; [post 25](ctx-025), Section 6).

![A table of nine parts of the build, each with the post section it implements and where it departs from it. Only the bookend order matches its post exactly.](diagrams/01-module-map.svg)

*Not every departure is a fault. No tools means no tool-use guidance, and ranks from 0 do no harm.*

Most of these ideas lost something on the way into code. No demo shows that. You find it when you hold the code against the idea.

---

## 10. Make it run

**Without a key.** The five tests check the chunker (three) and `rrf_merge` (two). They need no key, because no test calls a function that builds a client. They show that chunks keep to their size and that an item ranked low twice stays last. Header, index, re-ranker, packing and answers are untested. [`offline_core.py`](codebox) runs some of these on the workshop's pages, with stand-ins for the providers.

<details>
<summary>Show the script's output</summary>

```text
1. Size of the build
   __init__.py     6 lines
   chat.py        39 lines
   eval.py        48 lines
   ingest.py     120 lines
   llm.py         47 lines
   prompt.py      24 lines
   retrieve.py    97 lines
   src/rag       381 lines of Python

2. Chunking (ingest.py)
   CHUNK_TARGET = 500, CHUNK_OVERLAP = 80, both counted in words
   hire.md      86 words, 108 tokens -> 1 chunk
   repairs.md   86 words, 116 tokens -> 1 chunk
   both pages: 172 words, 224 tokens, 1.30 tokens per word; 500 such words are about 650 tokens
   test text, 1200 words -> 3 chunks of [498, 498, 366] words
   words repeated from the previous chunk: [81, 81]

3. The hire page, edited once (ingest_path)
   the old page:                    1 new chunk,  1 in the index
   the old page again:              0 new chunks, 1 in the index
   the edited page:                 1 new chunk,  2 in the index
      [Document: hire] ... A swap to a larger size is free at any time.
      [Document: hire] ... The exchange costs 15 euros, which covers setting up the larger instrument.
   the same page, another model:    0 new chunks, 2 in the index

4. Fusion and re-ranking (retrieve.py)
   rrf_merge(['x', 'y', 'z'], ['y', 'x', 'z']) -> ['x', 'y', 'z']
   scores: x 0.033060, y 0.033060, z 0.032258  (x and y tie)
   first place adds 1/(60 + 0) = 0.016667; counted from 1 it would add 1/61 = 0.016393
   ranks from 0 with k = 60 score like ranks from 1 with k = 59: True
   key set only as CO_API_KEY: rerank keeps the fused order ['c1', 'c2', 'c3', 'c4', 'c5'], Cohere clients built: 0

5. Packing (prompt.py)
   five hits in rank order 1 to 5 are packed as: 1, 3, 4, 5, 2
   two hits are packed as: 1, 2
   messages: ['system', 'user']
   system prompt blocks: ['Identity', 'Rules', 'Format', 'Knowledge']; 128 words, 172 tokens
   both pages packed: user message 277 tokens; its first and last lines:
     Sources:
     [hire] [Document: hire]
     ...
     Question: How soon is a hire deposit returned?

6. The golden set (tests/fixtures.json)
   Who has to approve a repair of 400 euros?
   How soon is a hire deposit returned?
   How long does it take to rehair a bow?
```

</details>

**With keys.** Ingestion calls Claude Haiku 5.5 once for each new chunk and Voyage AI once for each file that has one. A question costs a Voyage AI embedding, a Cohere re-rank and a call to Claude Sonnet 5.6. The evaluation does that for each fixture, retrieves a second time, and then calls OpenAI's models to judge.

We made no such calls for this post. The real client libraries ran all three steps against a local stand-in for the four providers. That shows that the parts fit together, and not how good the answers are.

---

## Case file: the week before the orchestra

It is September, and the school orchestra starts on Monday. The nephew has gone to university, and the bot is yours. By now the workshop has a long `handbook.md` beside its two pages. (All of this is invented.)

**Tuesday, 12:00.** You delete the old hire chunk from Chroma. You list the index: one record for the page, 15 euros. At 12:05 the bot on the website still tells a mother that swaps are free.

> **Case question 1.** What do you do?
>
> - **A.** Ingest the page once more, so that its header is written again.
> - **B.** Wait five minutes, until the provider's prompt cache has expired.
> - **C.** Restart the chatbot.

<details>
<summary>Check your answer</summary>

**C.** The process read all chunks at its first question and has worked from that copy ever since. The deleted text is still in it, and BM25 still finds it. We tried this on the build. The copy also works the other way: a chunk that is new to the index is missing from it, and is dropped even if Chroma finds it. Nobody restarted the bot in June. So the model that answered the father never saw the new rule.

A changes nothing, because the index is already right. And a prompt cache (B) saves the work on an identical beginning. It does not bring old text back, and here nothing is cached anyway.

</details>

**Wednesday.** A customer reads: "Returning a violin late costs 15 euros [handbook]." There is no such fee. Thanks to your new log, you can see the packed source:

```text
[handbook] [Document: handbook]
[Summary: This chunk sets out the fee for returning an instrument late.]

The fee is 15 euros and is paid at the counter. Please bring the case and the bow ...
```

The heading, "Exchanging for a larger size", stands in the chunk before.

> **Case question 2.** Where did the mistake begin?
>
> - **A.** In the summary line
> - **B.** In the search, which packed a chunk about something else
> - **C.** In the answer, because Claude Sonnet 5.6 made up a fee

<details>
<summary>Check your answer</summary>

**A.** The header model got a title and a chunk that never names the exchange, and wrote a plausible guess. That guess was embedded and indexed with the chunk, so the search did its job when it brought the chunk to a question about late returns. And the generator repeated what its source said. One invented sentence misled both lanes. Give the header model the whole handbook.

</details>

**Thursday.** The limit goes up: only repairs over 300 euros need the master maker's approval now. You edit `repairs.md`, delete its old chunk, ingest and restart. A customer asks who has to approve a repair of 250 euros, and the bot says: "The master maker."

> **Case question 3.** What did you miss?
>
> - **A.** The golden question about 400 euros, which was written for the old rule
> - **B.** The system prompt
> - **C.** The header of the chunk, which was written for the old text

<details>
<summary>Check your answer</summary>

**B.** The Knowledge block still says 200 euros. A fact in two places has to be changed in two places, and nothing reminds you. The header (C) is new, because an edited text gets a new id and a new header. The golden question (A) plays no part when a customer asks. But look at it: 400 euros need approval under both limits, so a right answer to it does not show that a limit is out of date.

</details>

<details>
<summary>Close the case</summary>

Before Monday, build the manifest, so that a new version of a page replaces the old one, and restart the bot after every ingest. Write the headers from the whole document. Keep the limit in `repairs.md` alone. Add two golden questions, one about 250 euros and the one that the father asked. He gets his 15 euros back, because the workshop's own website had promised a free swap.

</details>

---

## Common pitfalls

You have now met each of these:

1. Adding the new version of a page without deleting the old one.
2. Changing the embedding model and expecting the next ingest to notice.
3. A number without a unit, such as a chunk size in words that everybody reads as tokens.
4. A fallback that says nothing, such as a re-ranker that a key name switches off.
5. Borrowing the published gains of a method after leaving out the part that produced them.
6. A golden question that the system prompt answers, in an evaluation that nobody has to pass.

---

## Further reading

- Anthropic, ["Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval) (September 2024).
- Cormack, G. V. *et al.*, ["Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods"](https://doi.org/10.1145/1571941.1572114) (SIGIR 2009).
- Es, S. *et al.*, ["Ragas: Automated Evaluation of Retrieval Augmented Generation"](https://arxiv.org/abs/2309.15217) (EACL 2024 demo), and the [Ragas documentation](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/).
- Anthropic, ["Claude Sonnet 5.6 migration guide"](https://platform.claude.com/docs/en/models/sonnet-5-6/migration-guide) and ["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).
- Voyage AI, ["Text embeddings"](https://docs.voyageai.com/docs/embeddings), and Cohere, ["Rerank"](https://docs.cohere.com/docs/rerank).
- LangChain, ["RAG from scratch"](https://github.com/langchain-ai/rag-from-scratch): notebooks to a video series.

All documentation was consulted on 24 December 2026.

---

## What to read next

- **[Post 29 - Build #2: MCP server from scratch](ctx-029):** the second build, which puts tools behind the Model Context Protocol (MCP).
- **[Post 30 - Capstone: email reply agent](ctx-030):** the third build, an agent that also has to remember and to act.
