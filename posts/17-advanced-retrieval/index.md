# 17 - Advanced retrieval

> **TL;DR.** An assistant can quote five records without an error and still give the wrong total. Four shapes of question defeat the standard pipeline of retrieval-augmented generation (RAG), and each needs another way to fetch its answer. We try them on toy data, let a small router choose, and estimate what each costs, for one question and for a whole session.

![A router sends multi-hop questions to GraphRAG, whole-document ones to a long-context load, structured ones to text-to-SQL, rare exact identifiers to late interaction, and the rest to hybrid RAG; every route fills layer 04.](diagrams/00-hero-router.svg)

*We meet the four new routes one by one, and then the router.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Hybrid RAG returns a few passages that resemble the question.** It fails when the answer is a path, a computed number or a whole document, and it can miss one rare word.
- **A graph finds what shares no word with the question.** On our toy corpus, recall rose from 0.00 to 1.00. So did a second query, without any graph.
- **Late interaction keeps one vector per token.** An exact match on an error code then counts in full. The index is 33 times as large at our sizes, or about 5 times when compressed.
- **Text-to-SQL counts, and it can count the wrong thing.** A query that runs is not yet a query that answers the question.
- **Per question, a cached 25,000-token contract is cheaper than five fresh chunks.** Over a session it is cheaper only from the 41st question on, because the first call pays for the write.
- **A router needs a score for each route.** Overall accuracy can look good while the rare shapes all go astray.

**Have ten minutes?** Read [Section 2](#2-four-shapes-four-ceilings) for the shapes, [Section 8](#8-estimating-the-overhead-before-committing) for the costs, and [the case file](#case-file-the-town-archive) to choose a route yourself.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 11 - RAG in depth](ctx-011).
>
> **Safe to skip?** Yes, if you can sort failing questions by shape, send each to its technique, and estimate what that technique costs first.
>
> **After reading, you will be able to:**
>
> - Recognise the four question shapes that defeat hybrid RAG: multi-hop, whole document, structured data and rare exact terms.
> - Pick GraphRAG, late interaction, text-to-SQL or long-context loading for each shape, and say why hybrid RAG fails there.
> - Compute a MaxSim score from token similarities and explain why it keeps a rare-term match that one pooled vector loses.
> - Estimate a technique's overhead before committing to it: offline build calls, index size, and tokens and dollars per question.
> - Design a router that sends each question to its technique, with hybrid RAG as the default and a labelled set to catch misroutes.

---

## 1. The question: which questions defeat hybrid RAG?

The archive of a small town, which we invented, has an assistant for its old registers. The archivist asks how many children were baptised in 1866.

"Five," it says, and cites five entries. All five are genuine. And in 1867? "Five."

The register has 214 entries for 1866. The assistant packs five chunks per question, and it counted those.

This is **hybrid RAG** as in [post 11](ctx-011): a search by meaning and one by words (BM25), fused and re-ranked, with the top few chunks packed into layer 04, retrieved chunks. It works when the answer stands in one or two passages that resemble the question. Which questions defeat it, however well we tune it, and what serves them at what cost? The new routes are still the select operation of [post 07](ctx-007), but they fetch another unit: a path, a row, a document or a token.

---

## 2. Four shapes, four ceilings

Each shape meets a ceiling, because its answer is not the kind of thing that the pipeline returns:

| Shape | Example question | Why hybrid RAG fails | Technique |
|---|---|---|---|
| Multi-hop | "Which suppliers are downstream of vendors that failed our 2024 audit?" | The documents with the second fact never mention the first | GraphRAG |
| Whole document | "Summarise the key risks raised in this 200-page filing." | The answer needs all of it, not the best five chunks | Long-context load |
| Structured data | "How many tickets did the Bangalore team close last quarter?" | A count over rows is computed, not found in a passage | Text-to-SQL |
| Rare exact term | "What does error E-4012 mean when exporting invoices?" | One vector per chunk washes out a match on one rare token | Late interaction |

The fourth ceiling is the softest, because the search by words often finds such a term (Section 4).

> **Tip.** Before you build anything, label a sample of real questions by shape, to learn how much traffic each shape gets. To see the ceilings, send twelve questions, three per shape, through hybrid RAG.

---

## 3. GraphRAG: when the answer is a path

The audit question needs two facts: which vendors failed, and who buys from them. The second stands in documents that never mention the audit.

**The technique.** Offline, a model extracts **entities** (firms, people, products) from each chunk as nodes, and their relations (supplies, owns, cites) as edges that remember their source chunk. Online, we start at the entities in the question, or in the first documents found, and walk a fixed number of **hops**. The chunks behind the walked edges go into layer 04.

[`two_hop.py`](codebox) tries it on eight one-sentence documents. A regular expression stands in for the model:

```text
single hop   packed d1, d2, d7   recall 0.00
two-step     packed d1, d4, d3   recall 1.00   (second query: Acme Metals Borealis Plastics)
graph        packed d1, d3, d4   recall 1.00
```

![Single hop packs d1, d2 and d7, recall 0.00. The graph starts from the failed vendors named in d1 and walks one hop to Corvid Tools (d3) and Delta Assembly (d4), recall 1.00.](diagrams/01-two-hop.svg)

*BM25 finds the audit report and two documents that share its words. The buyers share none, but they are one edge away.*

The two-step run takes the vendors' names from the first document and searches again ([post 09](ctx-009)'s decomposition). One bridge needs no graph. A graph pays when the same relations are asked about repeatedly, or when the chain is too long to follow query by query.

> **Predict first.** In a graph of 2,000 entities, each links to four others at random. How many entities are within three hops of one starting point?
>
> - **A.** About 80
> - **B.** 12, four for each hop
> - **C.** 64, because it is four times four times four

<details>
<summary>Check your prediction</summary>

**A.** The hops add up: $4 + 16 + 64 = 84$. The script counts 82, because a few links lead back to entities that were already reached. Answer C counts only the last hop. Within four hops it is 308.

</details>

> **Watch out.** Every entity reached brings its source chunks along. Leave the depth open "to be safe", and layer 04 fills with relations that nobody asked about, the distraction of [post 06](ctx-006). Set the depth from the question: two facts and one bridge need one hop.

### What Edge et al. measured

Microsoft Research's GraphRAG (Edge et al., ["From Local to Global"](https://arxiv.org/abs/2404.16130), arXiv v2, February 2025) also groups related entities into communities and summarises each in advance. It answers a global question ("what are the main themes?") by combining partial answers from the summaries.

On podcast transcripts (about 1 million tokens) and news articles (about 1.7 million), in 600-token chunks with a 100-token overlap, a model compared answers in pairs. It preferred the global approaches to vector RAG this often:

| Criterion | Podcasts | News |
|---|---|---|
| Comprehensiveness | 72 to 83% | 72 to 80% |
| Diversity | 75 to 82% | 62 to 71% |

The highest podcast values, 83 and 82%, belong to a variant that summarises the source text without any graph. Vector RAG gave the most direct answers. Answering from the top-level summaries took over 97% fewer tokens than summarising the source text. The percentages are preferences on global questions, and not accuracy. They do not cover our walk along the edges, or simple lookups.

The price is one model call per chunk, plus the summaries, and again for text that changes. Memory stores face the same choice: [post 16](ctx-016) covers Zep's temporal graph ([Rasmussen et al., 2025](https://arxiv.org/abs/2501.13956)).

> **Watch out.** Independent FAQ pages have few relations to follow, so a graph of them returns the default's answers at a higher price. And no walk can take an edge that the extraction missed.

---

## 4. Late interaction: when one rare token decides

Dense retrieval pools a whole chunk into one vector, and which token matched which is averaged away. If the answer hangs on one rare token, such as an error code, a part number or the name of a gene, a generic chunk that shares the common words can win. BM25 sees the code if the corpus spells it the same way. Even then, fusion can put a wrong chunk on top ([post 09](ctx-009)).

**The technique.** ColBERT (Khattab and Zaharia, SIGIR 2020) keeps one vector for every token. For each token $i$ of the query, **MaxSim** takes the highest similarity to any token $j$ of the document, and adds these maxima up:

$s(q, d) = \sum_i \max_j \mathbf{q}_i \cdot \mathbf{d}_j$

[`maxsim.py`](codebox) computes it on vectors that we wrote by hand:

```python
def maxsim(query, doc):
    """Late interaction: each query token keeps its best match anywhere in the document; the maxima add up."""
    return sum(max(dot(VEC[q], VEC[d]) for d in doc) for q in query)
```

> **Predict first.** We append fifty words about something else to a chunk, and the vectors of its old tokens stay as they were. What happens to its MaxSim score?
>
> - **A.** It falls, because the good match is diluted.
> - **B.** It stays the same or rises.
> - **C.** It rises by about fifty small similarities.

<details>
<summary>Check your prediction</summary>

**B.** Each query token keeps its best match, and more tokens can only offer a better one. Dilution is what happens to the pooled vector. Answer C sums over the document, but the sum runs over the query. There is a price: MaxSim does not mark long chunks down, and a long one gets more chances to match. (In a real model, a token's vector also depends on its neighbours, so the old vectors would shift.)

</details>

Now the query "fix error E-4012". Chunk A, eight tokens, holds the answer. Chunk B is a generic page about error messages:

![Similarity grids of the query tokens against each chunk, row maxima outlined. Chunk A: maxima 0.45, 0.98, 1.00, MaxSim 2.43, single vector 0.51. Chunk B: maxima 1.00, 1.00, 0.28, MaxSim 2.28, single vector 0.55.](diagrams/02-maxsim.svg)

*B matches the two common words exactly, and the code hardly at all. A matches the code exactly, and "error" through "stops".*

The single vector ranks B first, 0.55 to 0.51. MaxSim ranks A first, 2.43 to 2.28. Toy vectors show the mechanism. A real model cuts a code into pieces, and E-4013 can share most of them, so only your golden set can show the effect.

<details>
<summary>Show the end of the script's output</summary>

```text
score            single vector   MaxSim
A                         0.51     2.43
B                         0.55     2.28
single vector ranks B first; MaxSim ranks A first
```

</details>

In its paper, ColBERT ranked about as well as two much slower cross-encoders. You pay in storage.

<details>
<summary>Show what the papers measured</summary>

On MS MARCO passage ranking (development set), ColBERT re-ranked BM25's top 1,000. Its MRR@10, the mean reciprocal rank of the first relevant passage in the top ten, was 34.9 percent, against 34.7 and 36.0 for two BERT-base cross-encoders. Re-ranking took 61 milliseconds per query, against 10,700 (Khattab and Zaharia, Table 1).

ColBERTv2 (Santhanam et al., NAACL 2022) compresses each 256-byte vector to 20 or 36 bytes, and the MS MARCO index from 154 GiB to 16 or 25. The PLAID engine (Santhanam et al., CIKM 2022) cuts its search latency by up to 7 times on a GPU and 45 times on a CPU.

</details>

> **Watch out.** Repair your chunks first. A fact split between two chunks is still split in an index of tokens. Shorter chunks also remove much of the pooling problem. Late interaction suits a technical corpus whose rare-term questions still fail after that.

---

## 5. Structured retrieval: when the data is a table

Back to the baptisms. The nearest entries are not all entries, and the search does not say how many are missing. With **text-to-SQL**, a model translates the question into Structured Query Language (SQL), the application runs the query, and the rows go into layer 04. Four practices make it more dependable:

1. **Retrieve the schema.** Show the model only the tables that matter for this question, found by searching their descriptions. A warehouse of 500 tables at 60 tokens each (illustrative) is 30,000 tokens, almost all irrelevant.
2. **Add worked examples:** two or three similar pairs of question and SQL.
3. **Validate before running.** Parse the query and check it against the schema. An error goes back to the model for one repair.
4. **Run it read-only.** For a database user that cannot write, an injected `DROP TABLE` ends in an error ([post 23](ctx-023)).

> **Find the mistake.** The archive's table `baptisms` has one row per child, and `parents` has one row per parent. For 1866, the model writes this query, and it returns 428:
>
> ```sql
> SELECT COUNT(*)
> FROM baptisms b JOIN parents p ON p.baptism_id = b.id
> WHERE b.year = 1866;
> ```
>
> A colleague says: "It parses, every table and column exists, and it ran read-only. So 428 is right."

<details>
<summary>Show the mistake</summary>

**It counts parents.** The join makes one row for each recorded parent. Here every child has two, so 428 is twice 214. A child with one would count once, and a child with none would vanish. Practice 3 checks that a query *can run*, and not that it answers the question. Nothing here needs `parents` at all. A worked example that counts children would help the model, and a test question with a known count would catch the error.

</details>

The typical risk of this route is a wrong query with a plausible number. When the stakes are high, use a template that a person wrote.

<details>
<summary>Show what DIN-SQL measured</summary>

DIN-SQL (Pourreza and Rafiei, NeurIPS 2023) splits the translation into schema linking (practice 1 under another name), classification by complexity, generation and self-correction. It reports an execution accuracy of 85.3% on the holdout test set of Spider, where the best before was 79.9%, and 55.9% on that of BIRD. Splitting the task improved few-shot results by roughly 10%.

</details>

---

## 6. Long-context routing: when the question needs the whole document

A contract of 50 pages gets two questions: "Summarise the risks" and "What is the termination notice period?" For the first, five chunks are five fragments. For the second, 50 pages are 49 too many. So a rule or a short model call labels each question. Local ones take the default. For the others, the full text goes into layer 04, without any search.

Google's ["Long context"](https://aistudio.google.com/docs/long-context) page (consulted 23 December 2026) speaks of windows of "1 million or more tokens" and advises putting the query at the end, where this series has layer 06. With several pieces of information to find, it warns, "the model does not perform with the same accuracy". A document that fits is not always used in full ([post 06](ctx-006)).

**The cache makes it affordable.** At an illustrative 500 tokens a page, the contract has 25,000 tokens. On Claude Sonnet 5.6, input costs 2 dollars per million tokens. A five-minute cache write costs 1.25 times that, and a read 0.05 times (Anthropic, ["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing) and ["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching), consulted 23 December 2026). For the document alone, one question costs:

| How the contract is sent | Dollars |
|---|---|
| Uncached | 0.0500 |
| First call, writes the cache | 0.0625 |
| Later call, reads the cache | 0.0025 |

> **Watch out.** The discount needs an identical prefix ([post 05](ctx-005)). Put the document in front of the question and of everything else that changes, with a cache breakpoint at its end. Behind a request id, it is written again on every call.

This route suits questions that need the whole document, if it fits the window (1,000,000 tokens on this model) with room to spare and is asked about often enough to stay cached. With one question per document, no call reads the cache.

---

## 7. The router

The **router** picks one route per question, and what no rule claims falls through to hybrid RAG. Rules are enough where shapes are easy to tell apart. Elsewhere, use a small model call with one line and one example per route. [`router.py`](codebox) uses rules:

```python
RULES = [  # (shape, pattern), checked in this order; the first match wins
    ("rare exact term", r"\b[A-Z]{1,4}-?\d{3,}\b"),
    ("structured", r"(?i)\b(how many|average|total|count of|per region|per month)\b"),
    ("multi-hop", r"(?i)\b(downstream|upstream|depend on|maintained by|who manages|managed by)\b"),
    ("whole document", r"(?i)\b(summari[sz]e|main themes|key risks|whole|from start to end)\b"),
]
```

Of fifteen labelled questions, three for each shape and three ordinary lookups, it sends one astray. "How many days of notice does the termination clause require?" goes to text-to-SQL.

<details>
<summary>Show the end of the script's output</summary>

```text
15  local lookup      text-to-SQL        How many days of notice does the termination clause require?   <- misrouted

routed as labelled: 14 of 15
questions per route: late interaction 3, text-to-SQL 4, GraphRAG 3, long-context load 3, hybrid RAG 2
```

</details>

"How many" usually asks for a count over rows, but here it asks for one number in one clause. The rule read the wording and missed the shape. We wrote the rules with these questions in view, so 14 of 15 is too kind.

A misroute seldom looks like one. A count sent to the default comes back as a confident "Five", and a multi-hop question as "I could not find that", with the answer one hop away.

> **Find the mistake.** A team labels 200 real questions, and 180 of them are local lookups. "Our router sends 184 of the 200 to the right route," they report. "That is 92 percent, so all routes are working."

<details>
<summary>Show the mistake</summary>

**A router that sends everything to the default would score 90 percent.** With 184 right, it is possible that all 180 lookups are fine and only 4 of the 20 other questions arrived where they should. The total cannot tell. Report the score for each shape, and collect more examples of the rare ones.

</details>

> **Tip.** Log the route next to every answer. Then you can see whether to repair the router or the route. [Post 20](ctx-020) builds the evaluation.

---

## 8. Estimating the overhead before committing

The size of each cost can be estimated before anything is built. [`route_costs.py`](codebox) does it for Claude Sonnet 5.6, at 2 dollars per million input tokens and 10 per million output tokens, with illustrative sizes:

![A table of five routes, offline work and cost per question at illustrative sizes: hybrid RAG 7.68 MB, 0.004 dollars; GraphRAG 12.40 dollars of extraction; late interaction 256 MB or 36 MB; text-to-SQL 0.0058 dollars a call; long context 0.05 dollars uncached, 0.0025 from the cache.](diagrams/03-route-costs.svg)

*What carries over to your system is the column and not the number.*

This counts the retrieved material and the calls that a route adds. It leaves out the rest of the prompt, the answer, embedding, re-ranking, servers, community summaries and thinking. Adaptive thinking is always on in this model and billed as output, so 500 tokens of it would almost double the price of the SQL call.

GraphRAG pays offline for model calls, and late interaction for storage: 33 times the single-vector index, or about 5 times when compressed.

The last row holds a surprise. From the cache, the whole contract costs 0.0025 dollars, and five fresh chunks cost 0.0040.

> **Predict first.** One analyst asks question after question about the same contract, never more than five minutes apart. From which question on has the whole contract cost less *in total* than five fresh chunks each time?
>
> - **A.** From the second, because a read is cheaper than five chunks
> - **B.** From about the tenth
> - **C.** From about the fortieth

<details>
<summary>Check your prediction</summary>

**C.** The first call writes the cache for 0.0625 dollars, 0.0585 more than five chunks. Each later question saves only 0.0015, and $0.0585 / 0.0015 = 39$. So the totals meet at question 40, at 0.16 dollars each, and from the 41st on the contract is cheaper. After ten questions it has cost 0.085 dollars, against 0.040.

![A line chart of the total cost of a session about one 25,000-token contract. Five fresh chunks per question rise steadily to 0.24 dollars at 60 questions. The cached contract starts at 0.0625, rises more slowly and ends at 0.21. The lines meet at question 40, at 0.16 dollars.](diagrams/04-session-cost.svg)

*In a short session, the contract earns its place with questions that five chunks cannot answer, and not with its price.*

</details>

<details>
<summary>Show the script's output, with two notes</summary>

```text
dollars per question, retrieved material only (Claude Sonnet 5.6, 23 December 2026)
  hybrid RAG     2,000 tokens        0.00400
  long context   25,000 tokens       uncached 0.05000, write 0.06250, read 0.00250
  text-to-SQL    one call 0.00580, with a repair 0.01160
  full schema    30,000 tokens       uncached 0.06000, read 0.00300; retrieved schema 0.00300
dollars per session, one contract
  10 questions   RAG 0.04000; long context uncached 0.50000, cached 0.08500
  40 questions   RAG 0.16000; long context uncached 2.00000, cached 0.16000
offline, 1,000,000-token corpus
  GraphRAG       2,000 extraction calls, 12.40 dollars (summaries and thinking not included)
  index          per chunk 7.68 MB; per token: ColBERT 256 MB (33.3 times), ColBERTv2 36 MB (4.7 times)
```

Two notes. The full schema of Section 5 costs 0.06 dollars uncached, more than the contract. Read from the cache, it costs 0.003 dollars, the same as the retrieved schema. Retrieval then wins only by offering fewer wrong tables.

The sizes are tokens of the model itself. Claude models from 4.7 on make about 30% more tokens from the same text than earlier ones, so count your own documents again before you compare with an old estimate.

</details>

> **Watch out.** Compare routes over the whole use. The price of a read hides the write, and each pause of more than five minutes means another write.

---

## 9. The shape of a production retrieval stack

We would build it in this order:

1. **The default:** hybrid retrieval, fusion, re-ranking and citations.
2. **Evaluation:** a golden set for each route and a labelled set for the router, as a gate for every change.
3. **The router.**
4. **The other routes,** as the unanswered questions demand. If two are equally urgent, take the cheaper first: text-to-SQL and the cached load need almost no building, late interaction (ColBERTv2 with PLAID) needs storage, and GraphRAG with a bounded walk needs a model call per chunk.

Every route writes into layer 04, so post 09's packing rules (budget, bookend order, source headers) also hold for rows, subgraphs and documents.

> **Tip.** When somebody says "we need GraphRAG", ask to see ten failed questions. The cure can be a missing reranker or a better chunker.

---

## 10. Make it run

The [code panel](codebox) holds [`two_hop.py`](codebox), [`maxsim.py`](codebox), [`router.py`](codebox) and [`route_costs.py`](codebox). They use only the standard library and call no model.

---

## Case file: the town archive

The archive is yours now. Last month, hybrid RAG answered 340 of 400 questions well. You read the other 60 and labelled them:

| What people asked | Failed | Where the answer is |
|---|---|---|
| Counts: "How many weddings in 1871?" | 31 | The registers, transcribed into a database |
| The schoolteacher's diary as a whole | 14 | One text of 120,000 tokens |
| Shelf marks: "What is in box K 17/4b?" | 11 | The box lists, as text |
| Families: "Who were Anna Brandt's grandparents?" | 4 | The same registers: child, father, mother |

The counts will go to text-to-SQL. A consultant adds: "The families are multi-hop, so they need GraphRAG."

> **Case question 1.** What do you build for the families?
>
> - **A.** GraphRAG, with a model that extracts who is whose child
> - **B.** Nothing new: text-to-SQL can take them.
> - **C.** Late interaction, because names are rare exact terms

<details>
<summary>Check your answer</summary>

**B.** The questions are multi-hop, as the consultant says. But extraction exists to turn text into edges, and here the tables already hold them: each row of `parents` ties a parent to a child. The query looks up Anna's parents and then theirs, matching on year as well, because names repeat, and the router has to learn to send it there. A model that reads the same rows would charge you for rebuilding the table, perhaps with mistakes. Answer C finds records that name Anna, and her grandparents' own records need not.

</details>

A school class will spend an afternoon with the diary: 120 questions on Claude Sonnet 5.6, one after another, never more than five minutes apart. Some need the whole diary, others one entry.

> **Case question 2.** You cache the diary. From which question on is it cheaper in total than five fresh chunks each time?
>
> - **A.** From about the fortieth, as with the contract
> - **B.** From about the 190th, because the diary is almost five times as long
> - **C.** From none

<details>
<summary>Check your answer</summary>

**C.** One read of the diary costs $120{,}000 \times 0.10 / 10^6 = 0.012$ dollars, three times the price of five chunks. The contract could catch up because its reads were cheaper. Here the gap grows with every question. The afternoon costs 1.73 dollars with the diary for all 120 questions, and 0.48 with chunks. Load it for the questions that need it whole, ask those one after another, and do not call it a saving: each new write costs 0.30 dollars.

</details>

For the shelf marks, you build a late-interaction index of the box lists and put the router of Section 7 in front, rules unchanged. Somebody asks: "What is in box K 17/4b?" The answer describes box K 17/4, politely and in detail.

> **Case question 3.** Where do you look first?
>
> - **A.** At the router's first rule
> - **B.** At MaxSim, which confuses two similar marks
> - **C.** At the chunks, which may hold several boxes

<details>
<summary>Check your answer</summary>

**A.** That rule wants one to four capital letters, perhaps a hyphen, and then at least three digits in a row. "K 17/4b" has a space, a slash and never more than two digits together. No other rule fires either, so the question fell through to hybrid RAG, and the new index was never asked. B and C may be faults as well, but this answer cannot show them. The logged route would have told you in a second.

</details>

<details>
<summary>Close the case</summary>

Build text-to-SQL first: it serves 35 of the 60 failures. Give the router a rule for shelf marks, and test whether exact search on the box lists already does the job before you pay for a per-token index. Load the diary for the class, on questions about the whole of it. Leave the graph alone until somebody brings questions that need one. And 214 children were baptised in 1866.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. An advanced technique before the default is tuned.
2. A count taken from the nearest rows, or from a query that merely runs.
3. A walk without a limit, or a graph over pages that are not related.
4. A long document behind something that changes, so that the cache never helps.
5. A price per call where the session decides.
6. One score for all routes.

---

## Further reading

- Edge, D. *et al.*, ["From Local to Global: A Graph RAG Approach to Query-Focused Summarization"](https://arxiv.org/abs/2404.16130) (Microsoft Research, arXiv 2024, v2 2025).
- Khattab, O. and Zaharia, M., ["ColBERT: Efficient and Effective Passage Search via Contextualized Late Interaction over BERT"](https://arxiv.org/abs/2004.12832) (SIGIR 2020).
- Santhanam, K. *et al.*, ["ColBERTv2: Effective and Efficient Retrieval via Lightweight Late Interaction"](https://arxiv.org/abs/2112.01488) (NAACL 2022), and ["PLAID: An Efficient Engine for Late Interaction Retrieval"](https://arxiv.org/abs/2205.09707) (CIKM 2022).
- Pourreza, M. and Rafiei, D., ["DIN-SQL: Decomposed In-Context Learning of Text-to-SQL with Self-Correction"](https://arxiv.org/abs/2304.11015) (NeurIPS 2023).
- Asai, A. *et al.*, ["Self-RAG"](https://arxiv.org/abs/2310.11511) (2023), and Yan, S.-Q. *et al.*, ["Corrective Retrieval Augmented Generation"](https://arxiv.org/abs/2401.15884) (2024): loops around a retriever, in which a model grades what comes back.
- Anthropic, ["Long context prompting for Claude 2.1"](https://claude.com/blog/claude-2-1-prompting) (December 2023): one sentence at the start of the answer raised that model's needle-in-a-haystack score from 27% to 98%.

---

## What to read next

- **[Post 18 - Context for reasoning models](ctx-018):** how thinking tokens change the budget that every route here fills.
- **[Post 25 - Long context vs. RAG: a decision framework](ctx-025):** the route of Section 6 grown into a full decision, with the benchmarks behind it.
