# 09 - Select strategies

> **TL;DR.** The right document is in your collection, and the assistant still answers from the wrong one. Choosing what a model reads is a pipeline of four stages, and a repair at the wrong stage can change nothing. We follow one question through all four, and measure on a toy collection which stage moves which number.

![Four stages from the user turn: construct the query, generate candidates for recall, re-rank for precision, pack for the budget. They pass on a search query, a top-N of 50 candidates, a top-k of 5, and layer 04, retrieved chunks.](diagrams/01-select-pipeline.svg)

***Recall** is the share of the relevant items that were found. **Precision** is the share of the packed items that are relevant.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Select is one operation with four levers:** query, candidates, re-rank and pack. Retrieval-augmented generation (RAG), tool selection, memory recall and the choice of examples all use them.
- **The first two stages decide what can be found.** On our toy corpus, a follow-up question sent as typed found none of its three articles. Rewritten, it found all three.
- **Two searches cover for each other.** A search by meaning misses error codes, and a search by words misses synonyms. Fused, they found all 18 relevant articles.
- **A reranker cannot add what the candidates lack.** On the toy corpus it lifted precision@3 from 0.67 to 0.78 and left recall@6 at 1.00.
- **Packing can undo good work.** Cut a bookend-packed text at a limit, and the second-best chunk loses its end.
- **Read the two numbers together.** Precision@k can rise while users lose answers.

**Have ten minutes?** Read [Section 3](#3-lever-2-candidate-generation) for hybrid search, [Section 8](#8-measuring-whether-it-works) for the two metrics, and [the case file](#case-file-the-wrong-jasmine) to use them.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 07 - Write, select, compress, isolate](ctx-007).
>
> **Safe to skip?** Yes, if you can trace a retrieval failure to the query, the candidates, the reranker or the packing, with recall@N and precision@k to show it.
>
> **After reading, you will be able to:**
>
> - Recognise RAG, tool selection, memory recall and few-shot picking as one select operation, and name the corpus, the query and the layer packed for each.
> - Explain what each of the four levers (query, candidates, re-rank, pack) does, and what it trades among recall, precision, latency and cost.
> - Compute recall@N and precision@k for a retrieval run, and say which lever can move each.
> - Fuse ranked lists with reciprocal rank fusion and pack the survivors in bookend order.
> - Pick the lever most likely to fix a given select failure, and tune the dials in a defensible order.

---

## 1. The question: why is select one operation?

A visitor to a botanical garden stands in front of a star jasmine and asks the garden's assistant when to prune it. The answer is polite, confident and about another plant, although the right record is in the collection. So the developer installs a better model for ranking the search results, and the assistant gives the same answer again. The garden is invented. What would you have repaired?

**Select** ([post 07](ctx-007)) decides which items enter the window for one call. Its best-known form is **retrieval-augmented generation (RAG)**: fetch relevant **chunks**, passages cut from longer documents, and add them to the prompt of a large language model (LLM). RAG is only one application. Here are three others:

- **Tool selection.** Which five of, say, 100 tools should the model see on this turn ([post 15](ctx-015))?
- **Memory recall.** Which handful of thousands of stored facts about this user belongs in this prompt ([post 16](ctx-016))?
- **Few-shot example selection.** Which two or three of dozens of worked examples best resemble this request?

All of them run the four stages of the figure, with two sizes. **Top-N** is the number of candidates that the search passes on, and we set it for recall. **Top-k** is the number that survives re-ranking and is packed, and the budget limits it. We start with top-50 and top-5 (illustrative). Real settings vary: Anthropic's ["Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval) (September 2024) re-ranked 150 candidates and passed 20 to the model.

---

## 2. Lever 1: query construction

What a person types is often a poor search query. Three patterns help.

**Query rewriting.** A small model call turns the message into a question that stands on its own: it resolves pronouns, adds context from the conversation, and drops the chatter. *"And the second one?"* becomes *"What was the closing price of NVIDIA on the second trading day of January 2024?"* Only the second gives a search a company, a date and a quantity to match.

**HyDE (Hypothetical Document Embeddings).** Many searches compare **embeddings**. An embedding is a list of numbers, a vector, that a model computes for a passage, so that passages with similar meanings get similar vectors. With HyDE, a model first drafts the answer that it expects, and we embed the draft and not the question. Like the documents, a draft uses the vocabulary of an answer.

> **Predict first.** A visitor asks when to cut back a star jasmine. The model drafts an answer with the right plant and the wrong month, and we search with the draft. What does the wrong month do?
>
> - **A.** Probably little, because the draft still reads like the right record
> - **B.** It leads the search to a plant that is pruned in that month
> - **C.** It ends up in the final answer, because the draft is in the window

<details>
<summary>Check your prediction</summary>

**A.** The plant, the subject and the vocabulary all still point to the right record, and one wrong word usually moves the vector only a little. The draft serves the search and is then thrown away. The window gets the real record, with the right month. A draft about the wrong plant would be another matter.

</details>

Gao et al. (arXiv, December 2022) report that HyDE, without relevance labels, beat the unsupervised retriever Contriever and performed comparably to fine-tuned ones in web search, question answering and fact verification, in several languages. It costs one extra model call per query, and the draft never enters the window.

**Expansion and decomposition.** Expansion searches with a few paraphrases and joins the results, trading a little latency for recall. Decomposition splits a question with several parts ("compare the refund rules of the annual and the monthly plan") into one query for each part.

Rewriting is usually the cheapest, and it repairs follow-up questions. HyDE suits a corpus that uses other words than its users do. The last two suit unpredictable or many-part questions.

> **Tip.** Log the query that was really sent, next to what the user typed. When an answer is wrong, read that line first.

---

## 3. Lever 2: candidate generation

Now we need **recall**: every relevant item, in a set small enough to re-rank.

### Two ways to search

**Dense retrieval** searches by meaning. We embed all chunks in advance and the query when it arrives, and take the chunks with the most similar vectors ([Karpukhin et al., 2020](https://arxiv.org/abs/2004.04906), for open-domain question answering). An **approximate nearest-neighbour (ANN)** index makes it fast and now and then misses a neighbour. Dense retrieval is strong on paraphrase. It is weak on identifiers, such as error codes or product numbers, that the embedding model never learned to tell apart.

**Sparse retrieval** searches by words, usually with **BM25** (Best Matching 25; Robertson and Zaragoza, 2009), as in Elasticsearch, OpenSearch or tantivy. A chunk scores for each query word that it contains, and more if the word is rare in the corpus or frequent in the chunk. Longer chunks are marked down. BM25 is strong on exact and rare words and weak on paraphrase: to BM25, "cancel" and "terminate" have nothing in common.

A **metadata filter** can restrict both to a date range, a source, a language or one customer, so that the rest cannot crowd out the relevant items. It needs labels written when the documents were ingested ([post 10](ctx-010)).

### Joining the lists

**Hybrid search** runs both searches within the filter and merges their lists. Their scores have no common scale, so **reciprocal rank fusion** (RRF; [Cormack, Clarke and Büttcher, 2009](https://doi.org/10.1145/1571941.1572114)) uses only the ranks. An item $d$ collects points from each list $i$ that contains it, at rank $r_i(d)$:

$\mathrm{RRF}(d) = \sum_i 1/(k + r_i(d))$

The constant $k$ softens the advantage of the very top ranks. It shares a letter with top-k and nothing else. The authors fixed $k = 60$ in a pilot experiment and found the choice not critical. RRF beat Condorcet fusion, an established method, and in most of their collections also the best single ranking.

<details>
<summary>Show the same rule as code</summary>

```python
def rrf(*ranked_lists, k=RRF_K):
    """Reciprocal rank fusion: each item scores the sum of 1 / (k + rank) over the lists it is in."""
    score = Counter()
    for ranked in ranked_lists:
        for rank, d in enumerate(ranked, start=1):
            score[d] += 1 / (k + rank)
    return sorted(score, key=lambda d: (-score[d], d))
```

</details>

Let's try it on a toy corpus, 36 one-sentence help articles for a made-up invoicing application. The question is "What does E-4012 mean?", and three articles are relevant: d10, which defines the code, d11 and d17. The two lists, best first, the dense one from a simple stand-in (Section 8):

- **BM25:** d17, d10, d11
- **Dense:** d16, d12, d13, d17, d15, d11

The dense list opens with *other* errors, because its search does not know this code. Article d17, first and fourth, scores $1/61 + 1/64 \approx 0.0320$ and wins. Article d11, third and sixth, comes second with 0.0310.

> **Predict first.** Which article takes third place in the fused list?
>
> - **A.** d10, because BM25 ranks it second
> - **B.** d16, although only the dense search found it
> - **C.** d12, because one of the lists ranks it second

<details>
<summary>Check your prediction</summary>

**B.** Each of the three stands in one list only. Article d16 is first there and scores $1/61 \approx 0.0164$. Articles d10 and d12 are second and score $1/62 \approx 0.0161$. RRF sees ranks and not reasons, so a confident mistake counts as much as a confident hit. If we packed the top three now, the article that defines the code would stay outside.

</details>

Agreement between the lists counts for more than one high rank. It does not always help: here fusion spoils BM25's perfect top three. By default, we fuse the top 30 of each search into a top-50 (illustrative).

### Better chunks, for both searches

**Contextual retrieval**, Anthropic's name, puts a short model-written note in front of each chunk before indexing, to say where it belongs in its document. Both searches then see it. In Anthropic's tests, the failure rate, the share of relevant chunks missing from the top 20, fell from 5.7 to 2.9 percent ([post 07](ctx-007) has the table). [Post 11](ctx-011) implements it.

---

## 4. Lever 3: re-ranking

We now have 50 candidates and room for five. **Re-ranking** scores the candidates again, more carefully, for **precision**. The usual reranker is a **cross-encoder**, a model that reads the query and one candidate together, so it can judge whether this candidate answers this question. The **bi-encoder** of dense retrieval embeds the two separately and only compares vectors.

Why not use it on everything? At an illustrative 20 milliseconds per pair, 50 candidates take one second. A corpus of 1,000,000 items would take 20,000 seconds, about 5.6 hours. That gap is why candidate generation exists.

Here is E-4012 again. The toy reranker checks how much of the question each candidate covers:

![Four ranked lists for the question about E-4012: BM25, dense, fused and re-ranked. The first three are d17, d11 and d16 after fusion, and d17, d11 and d10, all relevant, after re-ranking.](diagrams/04-one-question.svg)

*Relevant articles are shaded. Fusion lets a wrong article into the first three, and the reranker sends it back.*

> **Watch out.** A reranker sorts what it is given. If the right item is not among the candidates, you get a tidier list of wrong ones. Recall@N, measured on the candidates, stays where it was.

Anthropic measured this too. Re-ranking 150 candidates and passing on 20 lowered its failure rate from 2.9 to 1.9 percent, 67 percent below the 5.7 at the start.

> **Find the mistake.** A colleague objects: "If a reranker can't find anything new, the failure rate can't fall from 2.9 to 1.9 percent. One of the two must be wrong."

<details>
<summary>Show the mistake</summary>

**The two sentences count at different places.** The reranker cannot add to the 150 candidates, so recall@150 stays the same. The failure rate is counted on the 20 that are passed on. Some relevant chunks stood between places 21 and 150, and the reranker moved them up. Always ask at which cut a recall was measured.

</details>

The choice on 23 December 2026 includes Cohere's `rerank-v5.0-pro`, Voyage AI's `rerank-3` and BAAI's open-weight `bge-reranker-v2` family. The names change quickly.

---

## 5. Lever 4: packing

**Order them on purpose.** Liu et al. (["Lost in the Middle"](https://arxiv.org/abs/2307.03172), 2023) found that models often use the start and the end of a long input best ([post 03](ctx-003)). Hence the **bookend layout**: the best chunk first, the second best last, and the rest between them. [Post 06](ctx-006) draws it, and you have to measure whether it helps your system.

<details>
<summary>Show the layout as code</summary>

```python
def bookend(ranked):
    """Best first, second-best last, the rest in between in rank order."""
    if len(ranked) < 3:
        return list(ranked)
    return [ranked[0]] + ranked[2:] + [ranked[1]]
```

</details>

> **Predict first.** Five chunks of 800 tokens are packed in bookend order. The request builder cuts the text off after 3,600 tokens. What is lost?
>
> - **A.** Half of the weakest chunk
> - **B.** A little of each chunk
> - **C.** Half of the second-best chunk

<details>
<summary>Check your prediction</summary>

**C.** The order is 1, 3, 4, 5, 2, so the last 400 tokens belong to chunk 2. In plain score order, the cut would have hit the weakest chunk. Two sensible pieces of code can do harm together.

</details>

**Respect the budget by dropping, not by cutting.** If the chunks exceed the budget of layer 04 (by default 20 to 40 percent of the input, [post 04](ctx-004)), drop the lowest-ranked one before you order the rest. Otherwise a citation may end in mid-sentence.

**Remove near copies.** Two almost identical chunks add little and vote twice. An illustrative rule: if the **cosine similarity** of their vectors (1 when they point the same way) is above 0.9, drop the lower-ranked one.

**Trim inside a chunk.** Of a chunk of 800 tokens, perhaps 100 matter (illustrative sizes). A small model can extract them first, which is called contextual compression.

**Name the source.** Give each chunk a stable header, such as `[source: docs/refunds.md, chunk 3]`, and tell the model to quote it. Users get a citation, and you get a trail.

> **Watch out.** A citation is not a proof. The model can attach the wrong header or invent one, so check a sample by hand (Section 8).

---

## 6. The same pipeline, four times

Exchange the corpus, and the four levers stay:

![A table of four corpora: documents, tool schemas, memory rows and examples, each with its item, query, re-rank signal and layer: 04, 02, 03 and 04.](diagrams/02-four-corpora.svg)

*Only tool selection writes into the cached prefix. (MCP and MMR: see below.)*

**Tool selection.** The rewritten user turn searches the tools' schemas (name, description, parameters), a reranker orders them, and the best few go into layer 02, tools and MCP descriptions. MCP is the Model Context Protocol, which connects external tools. A short catalogue is also the first fix for a tool-storm, an agent that calls tool after tool without progress ([post 06](ctx-006)).

> **Watch out.** Layer 02 belongs to the stable prefix that a prompt cache reuses ([post 05](ctx-005)). Choose the tools afresh on every turn, and the storm may stop while the input bill rises. Keep a fixed core of tools, or choose among a few fixed groups.

One way around this: with Anthropic's ["Tool search tool"](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool) (consulted 23 December 2026), the model itself searches the catalogue. What it finds is added to the conversation, and the prefix stays untouched.

**Memory recall.** Build the query from the intent of the turn ("what does this user usually want when they ask this?") and not from its wording. Re-rank on relevance, recency and confidence: a memory from two years ago with relevance 0.9 may rank below yesterday's with 0.7 (illustrative scores). Layer 03 has a small budget, by default 5 to 10 percent of the input ([post 04](ctx-004)).

**Few-shot example selection.** Search a bank of labelled examples by meaning, within a filter on the label ("only examples of class C"). Start with two or three, since each costs tokens on every call, and measure whether another helps. Near copies teach little, so re-rank for diversity too: in **maximal marginal relevance** (MMR; Carbonell and Goldstein, 1998), a candidate loses points for its similarity to those already picked. Examples picked per turn go into layer 04, behind the cached prefix. A fixed set that never changes can live in layer 01 and be cached.

---

## 7. Tuning the system

If recall@N is poor, start with the query, the filter and N. Otherwise, turn the dials in this order. The values are illustrative, so confirm each on your own evaluation set.

1. **Reranker on or off.** It acts on precision directly, and the index stays as it is. On for production search, optional for low-stakes lookups.
2. **k, the packed count.** Start at 5, with 3 for short factual answers and up to 10 for answers that combine sources. Beyond that, we prefer better ranking to more chunks. Anthropic found 20 better than 10 or 5 in its tests, so measure.
3. **Top-N, the candidates.** Start at 50. Try 100 if recall@N is poor on rare queries, and 20 if re-ranking takes too long.
4. **Hybrid weighting.** RRF works without tuning. A weighted fusion can do slightly better, if you have labels.
5. **Chunk size.** Start at 400 to 600 tokens for prose and 200 to 300 for code, with 10 to 20 percent overlap. Tune by how often the supporting fact lies wholly inside one chunk ([post 11](ctx-011)).
6. **Embedding model.** Switch only after a benchmark on your own queries, because a public leaderboard does not know your corpus. A switch means embedding everything again.
7. **Query rewriting or HyDE.** HyDE helps where questions and documents use different words. If users ask follow-up questions, build rewriting in from the start.

> **Watch out.** Do not raise N and k together to repair recall. Recall@N improves, but a larger k also packs weaker chunks, and the answers can get worse. Change one setting at a time, and write down which number moved.

---

## 8. Measuring whether it works

Before you touch a dial, you need two numbers. Let $R$ be the set of items relevant to a query.

- **Recall@N** $= |R \cap \mathrm{top}N| / |R|$ is the share of the relevant items that reach the candidates. It judges the query and the candidate stage, and it caps everything after them.
- **Precision@k** $= |R \cap \mathrm{top}k| / k$ is the share of the packed items that are relevant. It judges the re-ranking and the choice of k, within what the candidates and the question allow. When it falls, expect distraction ([post 06](ctx-006)).

Both are averaged over test questions with labelled relevant items.

### The toy corpus, measured

[`select_pipeline.py`](codebox) asks our 36 articles six questions, each with three relevant articles. Two parts are stand-ins for models: the "dense" search maps words to hand-written groups, so that "terminate" matches "cancel", and the reranker checks how many of the question's groups and codes a candidate covers. Each list is cut at 6 and fused into a top-6, and the best 3 are packed.

<details>
<summary>Show the script's output</summary>

```text
corpus: 36 articles; 6 questions, 3 relevant articles each
each list top-6, fused by RRF (k = 60) into top-N = 6; packed top-k = 3

configuration       recall@6   precision@3
BM25 only               0.56          0.44
dense only              0.94          0.56
hybrid (RRF)            1.00          0.67
hybrid + re-rank        1.00          0.78
```

</details>

![Recall@6 and precision@3 on the toy corpus: BM25 only 0.56 and 0.44; dense only 0.94 and 0.56; hybrid (RRF) 1.00 and 0.67; hybrid plus re-rank 1.00 and 0.78.](diagrams/03-which-lever-moves.svg)

*On this corpus, fusion raises both numbers. The reranker then moves precision alone.*

BM25 finds nothing for "How do I get reimbursed for a yearly membership?", because the corpus never uses those words. The dense stand-in loses d10, which defines E-4012. Together they find all 18 relevant articles.

> **Predict first.** In the last configuration, we pack all six candidates and not three. What is the average precision@6?
>
> - **A.** 0.78, because the ranking has not changed
> - **B.** 0.50
> - **C.** 1.00, because every relevant article is now in the window

<details>
<summary>Check your prediction</summary>

**B.** Recall@6 is 1.00, so all three relevant articles are among the six candidates of every question. Three of six is 0.50. Answer C mixes up the metrics: finding every relevant article is recall. On this corpus, packing more buys the last relevant articles and pays with half the window.

</details>

The first lever shows up too, in a question that follows one about adding a team member:

```text
q4 asked     'And how do I take one away?': recall@6 0.00, precision@3 0.00
q4 rewritten "How do I remove a team member's access?": recall@6 1.00, precision@3 0.67
```

We wrote this corpus to show which lever moves which metric, and not how much a real system gains.

Neither of our two numbers sees the answer. **Citation accuracy** asks whether the chunk that the model cited contains the fact that it claimed. A person labels a weekly sample of real answers (50, for example), which catches packing and citation faults. End-to-end checks on a held-out set close the loop ([post 20](ctx-020)).

---

## Case file: the wrong jasmine

Our invented garden's assistant is now your job. A hybrid search within a filter gives a top-50, the new reranker orders it, and five plant records are packed. For 40 test questions, each with exactly one right record, recall@50 is exactly 0.90 and precision@5 exactly 0.18.

> **Case question 1.** "Four of five packed records are rubbish," says a colleague. "The reranker is no good." What do the numbers say?
>
> - **A.** The colleague is right, because precision judges the reranker.
> - **B.** The reranker packed every right record that it was given.
> - **C.** They cannot tell, because recall and precision use different cuts.

<details>
<summary>Check your answer</summary>

**B.** Recall@50 of 0.90 means that 36 of the 40 right records reached the candidates. Precision@5 of 0.18 means that 36 of the 200 packed records were right. All 36 came through. With one right record per question, precision@5 can never pass 0.20. The problem is the four records that the reranker never saw.

</details>

Four right records never reached the candidates: star jasmine, Cape jasmine, Madagascar jasmine and Chilean jasmine. The log for the first:

```text
typed   When do I prune a star jasmine?
query   When should star jasmine be pruned?
filter  genus = Jasminum
dense   30 records, BM25 30 records
```

A small model sets the filter. The label in the flower bed says *Trachelospermum jasminoides*.

> **Case question 2.** What do you repair?
>
> - **A.** Top-N: raise it to 200, so that the record can slip in.
> - **B.** The query: use HyDE, so that it sounds more like a record.
> - **C.** The filter: match the common name too, or search without it when unsure.

<details>
<summary>Check your answer</summary>

**C.** The first word of the label is the genus, and it is not *Jasminum*. The filter removed the right record before either search began, so no larger N and no better query can bring it back. The other three plants are no true jasmines either. A filter is the one part of this stage that excludes an item outright, so a guessed filter needs a way out.

</details>

With the filter repaired, all 40 right records reach the window, and precision@5 is 0.20. Now somebody lowers k to 3 and reports success: 38 right records are packed, and precision has risen to 0.32.

> **Case question 3.** Do you ship it?
>
> - **A.** Not on this number: two questions have lost their only right record.
> - **B.** Yes, because precision rose by more than half.
> - **C.** Yes, because recall@50 is still 1.00, so nothing was lost.

<details>
<summary>Check your answer</summary>

**A.** Before, 40 of 200 packed records were right, and now it is 38 of 120. Precision rose because the divisor shrank. Recall@50 looks at the candidates and cannot see what the packing leaves out. A shorter context may still improve the other 38 answers, so compare whole answers before you decide.

</details>

<details>
<summary>Close the case</summary>

Repair the filter, keep k at 5 for now, and keep the new reranker, which was innocent all along. Add the four jasmines to the test set for good. And with one right record per question, report how often it is packed, next to precision@5. The garden's visitors do not care about 0.20. They want the right plant.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Searching with a follow-up question as the user typed it.
2. Buying a better reranker for an item that never reached the candidates.
3. Reading the $k$ of reciprocal rank fusion as top-k.
4. Cutting the packed text at the limit.
5. Forgetting the prompt cache when you select tools.
6. Tuning on one metric.

---

## Further reading

- Karpukhin, V. *et al.*, *["Dense Passage Retrieval for Open-Domain Question Answering"](https://arxiv.org/abs/2004.04906)* (EMNLP 2020).
- Robertson, S. and Zaragoza, H., *["The Probabilistic Relevance Framework: BM25 and Beyond"](https://doi.org/10.1561/1500000019)* (2009).
- Cormack, G. V. *et al.*, *["Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods"](https://doi.org/10.1145/1571941.1572114)* (SIGIR 2009).
- Gao, L. *et al.*, *["Precise Zero-Shot Dense Retrieval without Relevance Labels"](https://arxiv.org/abs/2212.10496)* (arXiv 2022, ACL 2023): HyDE.
- Anthropic, *["Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval)* (September 2024).
- Liu, N. F. *et al.*, *["Lost in the Middle: How Language Models Use Long Contexts"](https://arxiv.org/abs/2307.03172)* (arXiv 2023, TACL 2024).
- Carbonell, J. and Goldstein, J., *["The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries"](https://doi.org/10.1145/290941.291025)* (SIGIR 1998).
- Cohere, *["Rerank"](https://docs.cohere.com/)*; Voyage AI, *["Rerankers"](https://docs.voyageai.com/)*; BAAI, *["bge-reranker-v2"](https://huggingface.co/BAAI/bge-reranker-v2-m3)*.

---

## What to read next

- **[Post 10 - Data ingestion and document pipelines](ctx-010):** what a search can ever find is decided here.
- **[Post 11 - RAG in depth](ctx-011):** the same pipeline over documents, end to end.
