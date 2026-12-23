# 11 - RAG in depth

> **TL;DR.** An assistant quotes a document word for word, links to the right page, and still gives the wrong answer. Retrieval-augmented generation (RAG) lets a model answer from your documents, and a first version takes an afternoon. This post covers the choices that come after, from cutting the documents to checking the citations. We test some on a toy corpus, and one sensible improvement disappoints.

![Two lanes. Offline: documents, chunk, add context, embed and index, index. Online: query, candidates (top-50), re-rank (top-5), pack into layer 04, model, with metrics for three stages.](diagrams/00-hero-rag-pipeline.svg)

*The upper lane decides what any question can find, the lower one what this question does find.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **The offline half sets the ceiling.** If a fact is cut in half or loses its heading before indexing, no search can put it back.
- **A whole sentence can still be half a fact.** "Anything above that needs a manager's sign-off" says nothing about the amount.
- **A short note in front of each chunk helps.** In Anthropic's tests, contextual retrieval cut failed retrievals by 49 percent, and by 67 percent with a reranker.
- **It does not help every search.** On our toy corpus, headers lifted one ranker's recall@3 from 0.7 to 0.9 and left BM25 where it was.
- **A citation that exists can still be wrong.** Check that the cited chunk contains the claim.
- **On 100 questions, two points are noise.** Read which answers changed, and not only the total.
- **Sometimes RAG is the wrong tool:** when everything fits the window, when the task needs all of it, or when the data is a table.

**Have ten minutes?** Read [Section 2](#2-offline-chunking-and-contextual-retrieval) for chunks that make sense alone, [Section 6](#6-evaluation-the-harness-without-which-nothing-improves) for the harness, and [the case file](#case-file-the-snow-plough) to find a fault stage by stage.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 09 - Select strategies](ctx-009), [Post 10 - Data ingestion and document pipelines](ctx-010).
>
> **Safe to skip?** Yes, if you can debug a RAG pipeline stage by stage, with contextual headers, hybrid retrieval, re-ranking, cited answers and a regression gate.
>
> **After reading, you will be able to:**
>
> - Walk through every stage of a production RAG pipeline, offline and online, and name what fails at each.
> - Choose a splitter family, a chunk size and an overlap, and check that chunking keeps every fact whole.
> - Apply contextual retrieval, hybrid search with reciprocal rank fusion, and cross-encoder reranking, and say what each fixes.
> - Wire a minimum evaluation harness (golden set, recall@N, citation accuracy, answer correctness, regression gate) and read whether a change helped.
> - Decide when RAG is the wrong tool: a corpus that fits the window, a task that needs all of it, or data in tables.

---

## 1. The question: what separates a demo RAG from a production one?

The staff of a mountain railway, which we invented, ask an assistant about their rule book: "How many coaches may the steam engine push to the summit?"

"Four," it says, and links to the page, which does say: "The limit is four coaches." The right answer is two.

The quotation is exact, and the model did what it was told. Where would you look for the fault?

RAG, named by [Lewis et al. (2020)](https://arxiv.org/abs/2005.11401), is the select operation of [post 09](ctx-009) run over documents, and it fills layer 04, retrieved chunks. It has two halves:

- The **offline** half runs once per document: chunk, add context, embed, index. It decides what any query can find, so it sets the ceiling.
- The **online** half runs on every user turn: query, candidates, re-rank, pack, generate. It decides how close an answer gets to the ceiling.

A demo embeds the documents and fetches the nearest few. What is missing?

---

## 2. Offline: chunking and contextual retrieval

A chunk is the unit that retrieval returns, so it has to make sense without its neighbours. There are three families of splitters, in our order of preference:

1. **Structure-aware:** split at headings, web page sections, PDF pages or functions in code (one function, one chunk, if the embedding model can read it). Best whenever the source has structure.
2. **Sentence-aware:** group whole sentences up to a token budget. The default for prose. LlamaIndex has a [`SentenceSplitter`](https://developers.llamaindex.ai/python/framework-api-reference/node_parsers/sentence_splitter/), and ours is `chunk` in [`chunk.py`](codebox).
3. **Fixed-length:** cut every *N* characters or tokens. The last resort, because it cuts through sentences.

Here are the last two on 38 words from our toy corpus, the rules of a made-up shop, with a budget of 30 words:

![Four sentences of 11, 10, 11 and 6 words. The fixed split cuts sentence 3 between "8:00" and "to 18:00". The sentence-aware chunks hold sentences 1 to 2 (21 words) and 2 to 4 (27 words).](diagrams/01-chunking.svg)

*The fixed split breaks the opening hours. The other keeps every sentence whole and repeats sentence 2.*

That repetition is the **overlap**. A fact at a boundary has a better chance to stand whole in one chunk, and the index grows in proportion.

> **Watch out.** A splitter can lose text without an error. If it takes every full stop for the end of a sentence, it breaks "4.95 dollars" or "example.com", and may drop the fragment. Check that the chunks of each document, joined, contain every word of the source.

How large should a chunk be? Start at 400 to 600 tokens for prose, with 10 to 20 percent overlap, and tune (illustrative sizes). Chunks of 100 to 200 are precise but often depend on their neighbours. Chunks over 1,000 bring text that only touches the answer, the distraction of [post 06](ctx-006).

> **Find the mistake.** Chunk 2 in the figure begins: "Anything above that needs a manager's sign-off ..." A colleague says: "No sentence is cut, so every chunk keeps its facts whole."

<details>
<summary>Show the mistake</summary>

**Above what?** The sentence before it says that agents can approve up to 1,000 dollars, and that sentence is only in chunk 1. A model that gets chunk 2 alone knows that a limit exists and cannot say what it is. A whole sentence is not always a whole fact. Here chunk 1 holds both sentences, so the overlap saved the fact, provided that the search returns chunk 1.

</details>

Two techniques help a chunk that needs its neighbours. **Parent-child retrieval** searches small chunks and hands the model the larger parent of each. **Late chunking** ([Günther et al., 2024](https://arxiv.org/abs/2409.04701)) first runs the whole document through a long-context embedding model and only then averages the token vectors of each chunk, so that a vector reflects its surroundings. Both add complexity, so try plain chunking first.

### Tell each chunk where it comes from

Back to the railway. The four coaches stood under the heading "Diesel engines". The splitter kept the sentence and lost the heading, and nothing downstream could know.

**Contextual retrieval** helps here. Anthropic's ["Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval) (September 2024) prepends "chunk-specific explanatory context to each chunk before embedding", usually 50 to 100 tokens. A model writes it from the whole document and the chunk. BM25, the search by words, indexes the same extended chunks.

> **Predict first.** A document of 8,000 tokens is cut into chunks of 800, and a model writes a note for each. How many input tokens do these calls send, without caching?
>
> - **A.** About 9,000, because the document is read once
> - **B.** About 16,000, once as a document and once as chunks
> - **C.** Almost 90,000

<details>
<summary>Check your prediction</summary>

**C.** There are ten chunks, so ten calls, and each sends the whole document and one chunk: $10 \times 8{,}800 = 88{,}000$ tokens, plus the instructions. The document is the same each time, which makes it a good prefix for the prompt cache of [post 05](ctx-005).

</details>

With prompt caching, the page puts the one-time cost at $1.02 per million document tokens (2024 prices, the sizes of our question, 50 tokens of instructions and 100 of context per chunk).

> **Watch out.** Do not save tokens by showing the model only the chunk. It cannot see the heading "Diesel engines" there, and may invent a plausible one.

What does the note buy? This is the share of relevant chunks missing from the top 20 (1 minus recall@20), averaged over four knowledge domains with the best embedding configuration:

![Anthropic's example chunk with and without its note. Below, the failure rate: 5.7% at the start, 3.7% with contextual embeddings (minus 35%), 2.9% with contextual BM25 too (minus 49%), 1.9% with re-ranking on top (minus 67%).](diagrams/02-contextual-retrieval.svg)

*All numbers are the page's own. Each reduction is measured from the same 5.7%.*

### The part that costs nothing

The document's title and the section's heading are known at ingestion ([post 10](ctx-010)). Our toy script puts them in front of each chunk, as in `[refunds-policy.md > Approval limits]`, and keeps a bare copy to compare.

<details>
<summary>Show the loop that does it</summary>

```python
chunks, headed = [], []
for doc, sections in CORPUS.items():
    for section, text in sections.items():
        for c in chunk(text, target_tokens=30, overlap_tokens=8):
            chunks.append(c.text)
            headed.append(f"[{doc} > {section}] {c.text}")
```

</details>

This header would have carried "Diesel engines" along. Telling chunk 2 that "that" means 1,000 dollars takes a note written by a model, which our offline script leaves out.

---

## 3. Offline: embedding model and index

**Choose the kind of embedding model before the name,** because names change fast. On 23 December 2026 you could have a hosted general model (OpenAI's `text-embedding-3-small`), a hosted one for law, finance or code (Voyage AI), or open weights (BAAI's `bge-large-en-v1.5`). Check the input limit: that last one reads 512 tokens, note included.

If a model exists for your domain or language, try it first. Make a shortlist from a ranking such as the Massive Text Embedding Benchmark (MTEB; [Muennighoff et al., 2022](https://arxiv.org/abs/2210.07316)), and decide on your own questions, because a leaderboard averages over tasks that are not yours.

> **Tip.** Repair the chunks before you shop for a newer model. A better vector of a broken chunk still describes a broken chunk.

**Take the vector database that is least work at your size.** For a prototype, Chroma or FAISS run inside your process. For one production server, add `pgvector` to a Postgres that you already have. A dedicated store (Pinecone, Weaviate, Qdrant, Milvus) is for many tenants, or for roughly ten million vectors and up (illustrative).

**Build a BM25 index over the same chunks** (Elasticsearch, OpenSearch, or our `BM25` class), for hybrid search.

**Keep a manifest:** each source document's hash, chunk ids, embedding-model version and time of ingestion. [Post 10](ctx-010) uses the hash to re-index only what changed.

---

## 4. Online: the four levers, recapped

[Post 09](ctx-009) explains these stages. Our starting values (illustrative):

1. **Query.** Rewrite the message from the last few turns: "and the second one?" finds nothing useful. Optionally, search with a drafted answer (HyDE, hypothetical document embeddings; [Gao et al., 2022](https://arxiv.org/abs/2212.10496)) or with a few paraphrases.
2. **Candidates.** Top-30 by meaning (dense) and top-30 by BM25, within any metadata filter, merged by reciprocal rank fusion (RRF) into a top-50.
3. **Re-rank.** A cross-encoder scores each candidate together with the query, and we keep the top-5. Cohere and Voyage AI host some. BAAI's `bge-reranker-v2-m3` has open weights.
4. **Pack.** Best chunk first, second best last ([post 06](ctx-006)). Drop near copies, keep the headers, and respect layer 04's budget.

RRF gives a chunk $d$ the score $\mathrm{RRF}(d) = \sum_i 1/(k + r_i(d))$, where $r_i(d)$ is its rank in list $i$, and $k = 60$ in [Cormack et al. (2009)](https://doi.org/10.1145/1571941.1572114). The order of the lists changes no score, and $k$ is not the k of top-k.

Below, it merges two rankings of our toy corpus. In place of a dense search, the offline script uses a **trigram ranker**, which compares texts by their pieces of three characters:

![Three ranked lists for "Can I get a refund on a gift card?" Chunk 0 holds the answer: second for BM25, first for the trigram ranker, first after fusion.](diagrams/03-rrf-fusion.svg)

*BM25's first chunk is not the answer. Ranks 2 and 1 beat ranks 1 and 3.*

> **Watch out.** Do not add the scores themselves. A cosine similarity may be near 0.8 and a BM25 score near 12 (illustrative), so BM25 would decide every ranking.

Of these stages, if recall@50 is good, we would add the reranker first. Post 09's precision@5 judges it, and the index stays as it is.

---

## 5. Generation: what the prompt should look like

Rules first, then the chunks, then the question:

```text
[layer 01, the system prompt]
Answer using only the sources given with the question.
1. If the answer is not in them, say
   "I could not find that in the provided sources."
2. After every claim, cite its source in brackets,
   e.g. [refunds-policy.md > Approval limits].
3. If two sources disagree, say so and cite both.

[layer 04, retrieved chunks]
[refunds-policy.md > Approval limits] Support agents can approve up to 1,000 dollars ...
[refunds-policy.md > Payment method] Card payments take five to ten business days ...

[layer 06, the user instruction]
Who signs off on a refund of 2,000 dollars?
```

Rule 1, the **"say so" rule**, discourages filling gaps from training. Rule 2 makes citations that a program can read. Rule 3 is a cheap defence against the conflict of [post 06](ctx-006).

> **Predict first.** Another customer reads: "Your card refund arrives within three days [refunds-policy.md > Payment method]." Which check catches this?
>
> - **A.** Making sure that every cited header was packed
> - **B.** Comparing the claim with the cited chunk's text
> - **C.** A stricter "say so" rule in layer 01

<details>
<summary>Check your prediction</summary>

**B.** The chunk says five to ten business days. Check A passes, because the header exists and was packed. It catches invented sources and nothing else. Rule C is for questions that the sources do not answer, and this one they do. A bracket after a sentence shows where to look. Somebody, or something, still has to look.

</details>

---

## 6. Evaluation: the harness without which nothing improves

A change can improve some answers and spoil others. To see which, you need a **golden set**: questions with their right answers, written by people who know the subject, each with the passage that holds the answer. A common start is 50 to 200 pairs (illustrative).

> **Watch out.** Do not label the passage as "chunk 412". Change the splitter, and that is another passage. Recall collapses, and you throw away a good change. Label a phrase or a span of the source.

How far can you trust the score? Measured on $n$ questions, a share $p$ has a standard error of $\sqrt{p(1-p)/n}$. With $n = 100$ and $p = 0.8$ that is 0.04, four percentage points, so a drop of two points cannot be told from noise. The list of questions that flipped between two versions tells you more than the totals.

### Three metrics on every change

- **Recall@N** judges retrieval: for what share of the questions is the gold passage in the top N? (With one passage per question, this is post 09's recall.) It is the cheapest, and it caps everything after it.
- **Citation accuracy** judges the step from retrieval to answer: does a packed chunk under the cited header contain the claim?
- **Answer correctness** judges the whole: does the answer agree with the gold answer?

A large language model (LLM) can judge the last two with a rubric, if people check a sample. ARES ([Saad-Falcon et al., 2023](https://arxiv.org/abs/2311.09476)) trains small judges for related questions, such as: is an answer faithful to the retrieved passage?

> **Find the mistake.** A teammate reports: "I doubled the chunks from 500 to 1,000 tokens, and recall@5 rose from 0.70 to 0.78. Larger chunks are easier to find." (Illustrative.)

<details>
<summary>Show the mistake</summary>

**The second version was allowed to return twice as much text.** Five chunks of 500 tokens are 2,500 tokens, and five of 1,000 are 5,000. Whoever may bring more pages will more often bring the right one. Compare at the same number of tokens, for example top-10 against top-5, and look at answer correctness too, because the model has to read the extra text.

</details>

> **Watch out.** Each metric guards only its own stage. Recall@50 can rise while answers get worse, if weaker chunks now reach the top-5.

Then add a **regression gate**: continuous integration (CI) runs the harness on every change, a drop larger than the noise blocks the merge, and somebody reads the lost answers. [Post 20](ctx-020) builds it in full.

### The harness in miniature

[`toy_rag.py`](codebox) asks our toy corpus, 17 chunks, ten questions as a customer would type them. It compares the two rankers of Section 4, with and without headers. Our BM25 matches only whole, identical words.

> **Predict first.** We put the title and the heading in front of every chunk. Whose recall@3 goes up?
>
> - **A.** Only the trigram ranker's
> - **B.** Only BM25's, because the headers add words to match
> - **C.** Both, because both now see more context

<details>
<summary>Check your prediction</summary>

**A.** The trigram ranker rises from 0.7 to 0.9, and BM25 stays at 0.9. The one question that BM25 misses asks whether a "refund" can be "approved", and the header says "refunds" and "Approval". To BM25 these are different words. A stemmer, which cuts words down to a common stem, would connect both pairs. The trigram ranker sees that most of the letters agree.

</details>

<details>
<summary>Show the table that the script prints</summary>

```text
4 documents, 10 sections, 17 chunks
retriever                 recall@1  recall@3  missed at 3
BM25, bare chunks              0.6       0.9  6
BM25, headed chunks            0.6       0.9  6
trigram, bare chunks           0.6       0.7  4, 6, 7
trigram, headed chunks         0.7       0.9  7
RRF of the two, headed         0.7       0.9  6
```

</details>

Which answers changed? None for BM25, which stays at 0.9. The trigram ranker rises from 0.7 to 0.9: headers win question 4 ("Lost parcels") and question 6 ("refunds-policy.md > Approval limits"). Fusing the two headed lists also gives 0.9, but it loses question 6 again: "Can a big refund be approved on a Saturday?" The answer says "Weekend requests wait". The trigram list has it second, BM25 only fifth, and the fused list fourth. Connecting Saturday with the weekend is what a real embedding model is for.

> **Tip.** Take the habit with you, and not the numbers. On ten questions, 0.7 against 0.9 is two answers, and says nothing about your corpus.

---

## 7. Where production RAG goes wrong

When an answer is wrong, follow the gold phrase: parsed text, chunks, candidates, packed chunks, answer. Start where it is first missing. Common symptoms, with [post 06](ctx-006)'s failure modes:

| Symptom | Cause | Failure mode | First fix |
|---|---|---|---|
| Fluent, confident, off-topic answers | No reranker, so near misses are packed | Distraction | Add a cross-encoder, lower top-k |
| A 30-word answer in a 1,500-token chunk (illustrative) | Chunks too large | Distraction | Smaller chunks, or parent-child |
| One document's question, answered from another | No metadata filter | Distraction | Filter by document, product or date |
| An outdated policy, cited with confidence | Old chunks still in the index | Conflict | Stamp source and date, replace chunks when the hash changes |
| Questions the sources do not answer get a confident, cited answer | No "say so" rule | Confusion | Add the rule, and check the citations |
| Quality drifts, nobody knows since when | No golden set | None: not a context fault | Build the harness of Section 6 |

---

## 8. When not to use RAG

- **Everything fits.** If a knowledge base is "smaller than 200,000 tokens (about 500 pages of material)", Anthropic's page of 2024 suggests putting all of it into the prompt. Cache it, but check the price of long prompts first ([post 05](ctx-005)).
- **The task needs all of it.** Summarising a 30-page document gains nothing from retrieval.
- **The data is a table.** "All customers in California with a churn risk above 0.7" is a database query in Structured Query Language (SQL).

[Post 17](ctx-017) routes each question to the right tool. [Post 25](ctx-025) compares RAG with a long context.

---

## 9. Make it run

The [code panel](codebox) holds `ragkit`, a small package whose offline core needs no other library: `read_corpus`, `chunk`, `BM25`, `rrf` and `bookend_pack`, with eight tests in [`test_core.py`](codebox). [`toy_rag.py`](codebox) uses it. Only [`generate.py`](codebox) asks a model. It needs an application programming interface (API) key and is not run here.

---

## Case file: the snow plough

You now run our invented railway's assistant. It answers from the rule book and maintenance notices, and every chunk carries its heading. Three answers were wrong last week, so you follow each gold phrase:

| Question | Parsed text | A chunk | Top-50 | Packed five |
|---|---|---|---|---|
| When may the snow plough run? | yes | no | no | no |
| How many coaches fit the summit loop? | yes | yes | yes | no |
| Who locks the lower gate? | yes | yes | yes | yes |

> **Case question 1.** The gold phrase for the plough is "from 4.30 to 6.00 only". Where is the fault?
>
> - **A.** In the parser, which misread the times
> - **B.** In the splitter
> - **C.** In the embedding model, to which numbers mean little

<details>
<summary>Check your answer</summary>

**B.** The parser did its work, because the phrase is in the parsed text. It is in no chunk, so the embedding model never saw it. The full stops in the times suggest how it was lost: a splitter that ends a sentence at each one. For the summit loop, look at the reranker, which had the chunk and did not keep it. For the gate, look at the prompt and at the answer, because retrieval did its job.

</details>

You repair the splitter. On 100 golden questions, correct answers rise from 80 to 82: seven won, five lost, all five about brakes.

> **Case question 2.** Do you release it?
>
> - **A.** Not yet. First you read the five.
> - **B.** Yes, because the total went up.
> - **C.** Yes, because two points are noise, so nothing got worse.

<details>
<summary>Check your answer</summary>

**A.** Two points are within the noise, as C says, but "no proof of a change" is not "no change". Five lost answers on one subject are a pattern worth reading. The new cuts may have separated the brake rules from something that they need. The total cannot show you that.

</details>

Then the workshop asks: "List every notice in force for coach 7." Some notices replace an older one, others do not.

> **Case question 3.** How do you serve it?
>
> - **A.** Raise top-k until all notices for a coach fit.
> - **B.** Add a rule: the newest notice wins.
> - **C.** Keep each notice's coach, date and "replaces" in a table.

<details>
<summary>Check your answer</summary>

**C.** The workshop needs a complete list, and a top-k returns the k best matches, however many exist. No setting tells you that one is missing. Rule B would let a new notice about the doors cancel an older one about the brakes. The three fields are rows and columns, so this is a question for a database.

</details>

<details>
<summary>Close the case</summary>

Keep the new splitter, add the check that no word gets lost, and hold the release until the five brake answers are right again. The rule book stays with RAG. The list of notices comes from a table, and the assistant sends such questions there. And the plough runs from 4.30 to 6.00, as it always did.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Whole sentences in chunks that make no sense alone.
2. A search with the follow-up message as typed.
3. A newer embedding model for broken chunks.
4. More chunks as a cure for the distraction that they often cause.
5. Trust in a citation because it exists.
6. No golden set, or RAG where the data is a table or already fits.

---

## Further reading

- Lewis, P. *et al.*, ["Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks"](https://arxiv.org/abs/2005.11401) (NeurIPS 2020).
- Anthropic, ["Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval) (September 2024).
- Cormack, G. V. *et al.*, ["Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods"](https://doi.org/10.1145/1571941.1572114) (SIGIR 2009).
- Günther, M. *et al.*, ["Late Chunking: Contextual Chunk Embeddings Using Long-Context Embedding Models"](https://arxiv.org/abs/2409.04701) (2024).
- Muennighoff, N. *et al.*, ["MTEB: Massive Text Embedding Benchmark"](https://arxiv.org/abs/2210.07316) (2022).
- Reranker documentation: [Cohere](https://docs.cohere.com/docs/rerank), [Voyage AI](https://docs.voyageai.com/) and [BAAI](https://huggingface.co/BAAI/bge-reranker-v2-m3).
- Saad-Falcon, J. *et al.*, ["ARES: An Automated Evaluation Framework for Retrieval-Augmented Generation Systems"](https://arxiv.org/abs/2311.09476) (NAACL 2024).
- Khattab, O. and Zaharia, M., ["ColBERT"](https://arxiv.org/abs/2004.12832) (SIGIR 2020): late interaction, in [post 17](ctx-017).

---

## What to read next

- **[Post 12 - Compress strategies](ctx-012):** what to do when retrieved chunks and history outgrow the budget.
- **[Post 20 - Evaluation](ctx-020):** the full harness that Section 6 sketches, with its judges and its CI gate.
