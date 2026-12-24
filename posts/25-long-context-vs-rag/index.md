# 25 - Long context vs. RAG: a decision framework

> **TL;DR.** A window of a million tokens invites you to paste in everything you have and to forget about retrieval-augmented generation (RAG). We ask four questions that decide whether that is wise, read the benchmarks for what they really measure, and price both designs for one day. Cached tokens have become cheaper, so the line between the two has moved. One kind of question, whose honest answer may be "never", stays with us until the end.

![A chain of four questions: fits with room to spare, stable enough to cache, each query needs most of it, the model can use it at that length. A no leads to RAG. At question 3, a small slice of a large corpus also leads to RAG, and a mix to a per-query router. Four yes answers lead to loading and caching the corpus.](diagrams/00-hero-long-context-vs-rag.svg)

*An answer that leaves the chain settles the workload, or that kind of query.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **A million tokens is less than it sounds.** On the current Claude tokeniser, that is about 555,000 words, or 70 half-hour scripts if you keep 30% of the window free.
- **Search cannot prove a "never".** RAG shows the model a few passages. A question about everything needs everything, or an honest "none found".
- **Models find one fact in a long text far better than they combine many.** In a benchmark of 2025, GPT-5 fell from 86% at 8,000 tokens to 46% at 128,000 on questions that can need every line of the text.
- **Without a cache, loading is out of the question for most workloads.** At our sizes it costs 26 times as much as RAG.
- **With a cache, the gap is small, and for small corpora it is gone.** A cached token on Claude Opus 5.6 costs a twentieth of a fresh one. At our sizes, loading a corpus of up to about 83,000 tokens is cheaper than retrieving from it.
- **A cache needs traffic.** A hundred questions spread over the day can cost more than a thousand, because each one finds the cache expired.
- **Many systems need both,** with a router that picks for each query and a separate test for each route.

**Have ten minutes?** Read [Section 2](#2-the-four-question-test) for the test, [Section 7](#7-cost-and-latency-arithmetic) for the money, and [the case file](#case-file-has-martha-ever) for a question that no search can answer.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 11 - RAG in depth](ctx-011), [Post 17 - Advanced retrieval](ctx-017).
>
> **Safe to skip?** Yes, if you can place a workload on long context, RAG or a router from its corpus and its queries, and work out the cost and the wait of each.
>
> **After reading, you will be able to:**
>
> - Match a workload to long context, RAG or a hybrid by answering the four questions of the test in order.
> - Read a long-context benchmark for what it measures, and tell a needle-in-a-haystack score from evidence of reasoning at length.
> - Estimate the cost and the time to first token of a long-context load against a retrieval call, with and without a cache hit.
> - Design a per-query router between long-context loading and RAG, and say what each route is evaluated on.

---

## 1. The question: does a million-token window replace retrieval?

A television serial, which we invented, has run for thirty years. Its writers' room has an assistant over all 1,200 scripts, and it is good at questions such as "In which episode does Martha sell the shop?" One day a writer asks: "Has Martha ever been shown to drive?"

"No," says the assistant, and cites five scenes in which somebody else drives her. So the room writes Martha's first driving lesson. The morning after the broadcast, the letters begin. In episode 214, Martha took the bakery van through the snow to fetch the midwife.

The assistant uses RAG ([post 11](ctx-011)): it searched the scripts and put the five best scenes into the prompt. The right one was not among them, and the model took "not in these five" for "never". A search can find a page, but no page says "never".

"Then give it everything," says the producer. The windows have grown, after all: Claude Opus 5.6, Sonnet 5.6 and Haiku 5.5 each hold 1,000,000 tokens (Anthropic, ["Models overview"](https://platform.claude.com/docs/en/models/overview)), and Google writes that many Gemini models "come with large context windows of 1 million or more tokens" (["Long context"](https://aistudio.google.com/docs/long-context)). On the current Claude tokeniser, a million tokens are about 555,000 words ([post 04](ctx-004)).

> **Predict first.** A half-hour script has about 5,550 words. You keep 30% of the window free for everything else (both numbers are illustrative). How many of the 1,200 scripts fit?
>
> - **A.** About 900
> - **B.** About 350
> - **C.** About 70

<details>
<summary>Check your prediction</summary>

**C.** A script takes about 10,000 tokens, and the window has room for 700,000. That is 70 scripts, less than two years of a serial with 40 episodes a year. All 1,200 make 12 million tokens, twelve full windows. A million sounds like everything, and it is one shelf.

</details>

For a small corpus, the producer is right. Anthropic's contextual-retrieval page of 2024 ([post 11](ctx-011), section 8) advises putting a knowledge base "smaller than 200,000 tokens (about 500 pages of material)" into the prompt whole, and caching it. A vector store for one 50-page document is the harder way to do an easy thing.

Many real corpora are larger, change more often, and are asked about one slice at a time. So where is the line, and how well do models use the room?

---

## 2. The four-question test

Ask the four questions in this order, because each can settle the case before the next.

**Question 1. Does the corpus fit in one window, with room to spare for everything else?** A 30-page contract does. The serial does not, and neither does a 200 GB collection of customer documents (an illustrative size). Such a corpus needs retrieval, although one part of it may pass the test on its own.

Room to spare matters because the window also holds the system prompt (layer 01), the tool descriptions (layer 02), the conversation history (layer 05) and the output ([post 04](ctx-004)). How much to reserve depends on your prompt and your answers.

**Question 2. Is the corpus stable enough to cache?** Loading is seldom affordable without prompt caching, and a cache hit needs an identical prefix ([post 05](ctx-005), section 4). If the corpus changes all day, as a customer's running project does, each change means another write. With RAG, a new document is chunked and indexed, and nothing else is recomputed. Each chunk also brings its source and date into layer 04, retrieved chunks.

> **Watch out.** Put the exact time or the question in front of the corpus, and the prefix differs from call to call. Then calls pay 1.25 times the input price to write the corpus, and none reads it. Whatever changes goes behind the corpus.

**Question 3. Does each query need most of the corpus, or a small slice?** A summary needs the whole document: the query is **global** and suits long context. A lookup needs one paragraph: it is **local**, and in a large corpus RAG answers it faster and cheaper.

"Has Martha ever driven?" sounds local and is global. So label a sample of your real query log. If global queries are rare and the corpus is large, use RAG and load a whole document now and then. If both are common, use a router (Section 6).

**Question 4. Can the model actually use the long context for this task?** The window says how much fits, and not how well it is read. Benchmarks give the general picture (Section 3), and your own evaluation gives the answer ([post 20](ctx-020)).

> **Tip.** Take ten or so real questions. Ask each once with the whole document loaded and once through the pipeline of post 11, and note accuracy, latency and cost. The answer can be yes for single facts and no for questions that combine them.

---

## 3. What the long-context benchmarks show

What a benchmark adds to plain reading is what it measures. **Needle in a haystack (NIAH)** adds the least: it hides one sentence in a long document and asks for it back ([post 03](ctx-003), section 8). Scores are splendid. The Gemini 1.5 report (Gemini Team, 2024) states "near-perfect retrieval (>99%) up to at least 10M tokens", and hence the claim that long context just works. But Google's own "Long context" page calls this "the most basic setup, where you have a single needle". With several, "the model does not perform with the same accuracy".

> **Good to know.** A needle score belongs to a model *and* a prompt. In December 2023, Anthropic added one sentence to the start of Claude 2.1's answer, and its score rose [from 27% to 98%](https://claude.com/blog/claude-2-1-prompting).

Four benchmarks of 2023 and 2024 ask for more:

- **RULER** ([Hsieh et al., NVIDIA, 2024](https://arxiv.org/abs/2404.06654)) adds more needles, keys and values, tracing a value through several steps, and aggregation.
- **BABILong** ([Kuratov et al., 2024](https://arxiv.org/abs/2406.10149)) scatters the facts of 20 reasoning tasks through long natural text.
- **LongBench** ([Bai et al., 2023](https://arxiv.org/abs/2308.14508)) collects 21 datasets, from questions about documents to code completion.
- **MRCR** (Multi-Round Co-reference Resolution, in [Vodrahalli et al., Google DeepMind, 2024](https://arxiv.org/abs/2409.12640)) asks for one answer from a long conversation, such as "the first poem about penguins", among very similar ones.

On RULER, BABILong and MRCR, most models got worse long before their window was full.

<details>
<summary>Show what each paper reports</summary>

- **RULER** has 13 tasks in all, run on 17 models at lengths from 4K to 128K tokens. "Despite achieving nearly perfect accuracy in the vanilla NIAH test, almost all models exhibit large performance drops as the context length increases." All models claimed 32K tokens or more, and "only half of them can maintain satisfactory performance at the length of 32K".
- **BABILong** (NeurIPS 2024) tests fact chaining, induction, deduction, counting, and lists and sets. Its authors report that "popular LLMs effectively utilize only 10-20% of the context and their performance declines sharply with increased reasoning complexity" (LLM: large language model). RAG was no free win: it achieved "a modest 60% accuracy on single-fact question answering, independent of context length". Even with a single supporting fact, most models held 85% accuracy only up to about 4,000 tokens.
- **LongBench** (ACL 2024) covers English and Chinese in six kinds of task: questions about one document, questions about several, summarisation, few-shot learning, synthetic tasks and code completion. Among its eight models, retrieval helped those that were weak at long context, "but the performance still lags behind models that have strong long context understanding capability".
- **MRCR** was introduced in the Gemini 1.5 report and is one of the three tasks of Michelangelo. "All models experience significant fall off in performance before 32K." After that drop, the Gemini models held their level from 128K up to 1M tokens, while the GPT and Claude models of 2024 had a steeper downward slope at 128K.

</details>

RULER also gives each model an **effective length** ([post 06](ctx-006)): the longest tested length at which its average stays above 85.6%, the score of Llama 2 7B at 4K.

![RULER averages at 4K and 128K tokens: Gemini-1.5-Pro 96.7, 94.4; GPT-4 96.6, 81.2; GradientAI/Llama3 (70B) 95.1, 72.1; Llama3.1 (70B) 96.5, 66.6; Qwen2 (72B) 96.9, 53.7. Only the first stays above the 85.6% threshold.](diagrams/01-ruler-scores-by-length.svg)

*All five start above 95%. Four cross the threshold inside the window that they claim.*

### Is that still true of newer models?

**Oolong** ([Bertsch et al.](https://arxiv.org/abs/2511.02817), 2025, revised 2026) asks questions that can need every line: sort many small pieces, then count or compare them. One part is synthetic, and the other uses transcripts of a role-playing show.

> **Predict first.** On Oolong's synthetic part, GPT-5 scores 86% with 8K tokens of text. What does it score with 128K, a length well inside its window?
>
> - **A.** About 46%
> - **B.** About 65%
> - **C.** About 80%

<details>
<summary>Check your prediction</summary>

**A.** It falls from 85.6 to 46.4. Gemini 3 Pro, the best model in the table, falls from 90.9 to 62.4. On the transcripts, GPT-5 scores 58.7 with one episode, 45.7 with two and 36.5 with three. Answer C is what a needle test would lead you to expect. But here many lines count, and the authors found that adding up the results is the bottleneck. At great lengths, some models also refused the task or ran out of output.

</details>

Our running models are not in that table. The [system card](https://www.anthropic.com/document/claude-opus-5-6-sonnet-5-6-system-card) of Claude Opus 5.6 (December 2026) tests something else: rebuilding programs inside one million-token window. The model scored 78.6%, and 95.4% when it was shown how much room was left. That tests long work in one window, not the combining of facts alone. Anthropic also warns: "As token count grows, accuracy and recall degrade" (["Context windows"](https://platform.claude.com/docs/en/build-with-claude/context-windows)).

**Finding one planted sentence at length often works well. In these tests, combining and tracing facts, or telling them apart, gets worse well before the window is full.** A million-token reader is not yet a million-token reasoner. For reasoning, a curated subset that is short enough to be used well is often safer. Take the method along, and not the numbers: measure at your real length, on your real task.

---

## 4. When long context wins

Loading beats retrieving for:

- **One document at a time.** You review a contract, summarise a paper or debug one repository. It fits, and the cache spreads its cost over the session.
- **Many worked examples.** A special classification task can profit from a few hundred of them (illustrative). Load and cache them all: a new selection for each query would break the cache.
- **Long working sessions.** A coding session keeps the files it has touched, and need not fetch them each turn.
- **Few questions, high stakes.** A full window on Claude Opus 5.6 costs 4 dollars of input uncached, and 20 cents from the cache. On this model, "A 900k-token request is billed at the same per-token rate as a 9k-token request" (Anthropic, ["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing)). In a legal review, a wrong answer costs more.

> **Watch out.** "Our retrieval was bad" is not on this list. The cause is often a poor chunker or a missing reranker ([post 11](ctx-011)). Loading everything is an expensive way around a small repair.

---

## 5. When RAG wins

Retrieval beats loading for:

- **Large or unbounded corpora** that fail question 1.
- **Corpora that change often.** Each change throws away the cached prefix and its savings.
- **Many queries of little value each,** over a large corpus. At a million queries a day (illustrative), a cent saved per query is 10,000 dollars a day.
- **Precision.** A good reranker hands the model a short, focused layer 04. A whole corpus surrounds the answer with material that can pull it off course, the distraction of [post 06](ctx-006).
- **Data of many tenants or users.** Loading one user's data is fine, and loading everybody's is not. Retrieval with a mandatory tenant filter keeps each prompt to its owner's data ([post 24](ctx-024)).

> **Watch out.** One cached prefix with the documents of all customers would save many cache writes. It would also let one customer's answer quote another's contract.

RAG remains the default for a corpus that the model cannot comfortably hold or cache. But what if the log holds both kinds of query? With one route, whole-document questions get five fragments, or lookups pay for the whole corpus.

---

## 6. Hybrid: routing per query

So a **router** picks the technique for each query ([post 17](ctx-017), section 7). Rules decide the easy cases, a small model call with a rubric decides the others, and RAG takes what is left. For an assistant over documents and a database:

```text
query
  whole-document task       ->  long-context load, document cached at the front of layer 04
  local lookup              ->  RAG, top-5 chunks after reranking
  multi-document synthesis  ->  RAG, top-15 chunks after reranking
  count over records        ->  text-to-SQL
```

**Text-to-SQL** turns the question into a database query (Structured Query Language). The numbers of chunks are illustrative.

A misroute can cost more than a weaker answer: a count that goes to vector search comes back as a confident number, taken from whichever rows were found. So test the router like any other component ([post 20](ctx-020)): label real queries, measure how many go the right way, and read every misroute. Question 4 still has to be asked of the long route.

> **Watch out.** Give each route its own cost and quality score. Otherwise a change that improves one route can spoil the queries next door, and nobody notices.

A second hybrid is **retrieve, then read long**. Fetch a generous set, say the top 30 (illustrative), and pack it into one long call. The model sees all candidates together, and the corpus stays out of the window. A golden set of questions with several sources shows whether that is worth the higher price.

---

## 7. Cost and latency arithmetic

Our workload is illustrative: 1,000 queries a day over 200,000 tokens, each with a 100-token question and a 500-token answer, thinking included. A RAG call has 5,000 input tokens in all, and 0.001 dollars go to embedding and reranking. Ten times a day, a quiet spell outlasts the cache's five minutes, and the corpus is written again.

Claude Opus 5.6 costs 4 dollars per million input tokens and 20 per million output tokens. A five-minute cache write costs 1.25 times the input price, and a read 0.05 times ("Pricing" and ["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching); [post 05](ctx-005)).

> **Predict first.** The corpus is forty times as long as the RAG prompt. If it is cached, how much more does the day cost than with RAG?
>
> - **A.** About ten times as much
> - **B.** About twice as much
> - **C.** About forty times as much

<details>
<summary>Check your prediction</summary>

**B.** It is 60 dollars against 31. Forty times the tokens at a twentieth of the price would be twice the input cost. The ten writes push that up, and the answers, which cost the same on both sides, pull it down again. Answer C forgets the discount of the cache.

</details>

Uncached, the corpus costs $200{,}000 \times 4 / 10^6 = 0.80$ dollars. Writing it costs 1.00, and reading it 0.04. The question and the answer add 0.0104. A RAG call costs $5{,}000 \times 4 / 10^6 = 0.02$ for its input, and 0.011 for the answer and the retrieval. [`cost_latency.py`](codebox) adds up the day:

![Dollars per day on Claude Opus 5.6. Long context, uncached: 810.40. Cached: 60.00 = 20.40 in full + 39.60 from the cache. Hybrid, 10% long: 42.54 = 11.04 + 3.60 + 27.90 of RAG calls. RAG: 31.00.](diagrams/02-cost-per-day.svg)

*Caching cuts the long-context day from 810.40 dollars, 26 times the price of RAG, to 60.00, about twice.*

### The line has moved

A cached token costs a twentieth of a fresh one here, so 100,000 cached tokens cost as much as a fresh prompt of 5,000. A smaller corpus that stays cached is *cheaper* to load than to search:

![Dollars per day against corpus size. RAG stays at 31. The cached corpus rises from 10 dollars to 60 at 200,000 tokens and crosses the RAG line at about 83,000 tokens.](diagrams/03-break-even-size.svg)

*Left of the crossing, loading everything is the cheaper design.*

With ten writes a day, the lines cross at about 83,000 tokens. At the prices of Claude Opus 4.6, which reads its cache at a tenth, they cross at about 46,000. The crossing moves with your RAG call and your writes, so work out your own.

This changes question 3: a small, stable and busy corpus can be cheaper to load even for local lookups, and no search stands in the way. Post 17 met the same rule. Its five chunks had 2,000 tokens, worth 40,000 cached ones. So the 25,000-token contract got cheaper from the 41st question on, and the 120,000-token diary never did.

> **Watch out.** The crossing belongs to one price list. Claude Haiku 5.5 reads its cache at a tenth of the input price, and past 100,000 prompt tokens, cached ones included, every rate is five times as high.

The hybrid sends only a tenth of the queries to the cached corpus.

> **Find the mistake.** A colleague plans that route: "A thousand cached queries cost 60 dollars a day. We send 100 of them, evenly around the clock. That will be 6 dollars."

<details>
<summary>Show the mistake</summary>

**The cache has expired each time.** A hundred queries in 24 hours are 14.4 minutes apart, and an entry lives for five. So each query writes the corpus again, and the day costs $100 \times 1.0104 = 101.04$ dollars: more than the thousand queries, and more than no caching at all (81.04). With the one-hour lifetime, the first write costs twice the input price, and each read renews the entry. Then the day costs 6.60 dollars. The hybrid's bar above assumes ten writes a day, which only holds if its long queries come in bursts.

</details>

<details>
<summary>Show the script's output</summary>

```text
room for a corpus in a 1,000,000-token window with a 30% reserve: 700,000 tokens
one full window of input: 4.00 dollars, or 0.20 from the cache

per query, Claude Opus 5.6, 200,000-token corpus, illustrative sizes
  long context, none   corpus 0.8000 + rest 0.0104 = 0.8104
  long context, write  corpus 1.0000 + rest 0.0104 = 1.0104
  long context, read   corpus 0.0400 + rest 0.0104 = 0.0504
  RAG                  5,000 in + 500 out + retrieval 0.001 = 0.0310

per day, 1,000 queries, 10 cache writes a day
  long context, uncached    810.40
  long context, cached       60.00   (paid in full 20.40, read from cache 39.60)
  hybrid, 10% long           42.54   (long 14.64: in full 11.04, cache 3.60; RAG 27.90)
  RAG                        31.00
  against RAG: uncached 26.1 times, cached 1.9 times, hybrid 1.4 times

corpus size at which a cached load costs as much as RAG, in tokens
  Opus 5.6: 103,000 if every call is a read, 83,065 with 10 writes a day
  Opus 4.6: 51,000 if every call is a read, 45,740 with 10 writes a day

the long route alone, 100 queries spread evenly over 24 hours, 14.4 minutes apart
  uncached 81.04, five-minute cache 101.04, one-hour cache 6.60

prefill before the first token, uncached, at 0.4 ms a token (illustrative)
  long context   80.04 s
  RAG             2.00 s
  decode of the 500-token answer, either route: 16.00 s
```

</details>

### The wait

At [post 04](ctx-004)'s illustrative rates for a frontier model, 0.4 milliseconds per input token and 32 per output token, the uncached corpus takes 80.04 seconds to read before the first token can appear, and the RAG call 2.00 seconds. The answer takes 16.00 seconds on either route. That flatters the long call, because the work of attention grows faster than the number of tokens ([post 03](ctx-003)).

A cache hit skips the prefix, so the first token comes sooner. Anthropic gives no figure for that, and we did not measure it ([post 05](ctx-005), section 5).

---

## 8. The forecast

This is our expectation, and not a measured trend:

- **Windows will keep growing.** The Gemini 1.5 report already tested recall up to 10 million tokens. Reasoning deep in the window will probably improve more slowly.
- **Cached tokens will keep getting cheaper.** Claude Fable 5.2 already reads its cache at a fortieth of its input price ([post 05](ctx-005)). Each cut favours long context.
- **Retrieval will improve too,** with better embedders, rerankers and routers.
- **Hybrids will stay the usual answer in production,** because neither extreme fits most workloads.

So **build a router, not a religion**. A system built on "long context will replace retrieval" or "retrieval will always win" is rebuilt when prices move. With a router, you change a rule.

---

## Case file: has Martha ever

The writers' room is now yours to advise. The 1,200 scripts are final: 30 seasons of 40 scripts, 400,000 tokens each. RAG answers the many local questions well. But 25 times a week, somebody asks an "ever": "Has Paul ever been in hospital?" The model is Claude Opus 5.6.

> **Case question 1.** How should it answer an "ever"?
>
> - **A.** Send each season to the model in a call of its own, 30 calls per question, and collect the scenes.
> - **B.** Retrieve, then read long: the top 30 scenes in place of the top five.
> - **C.** Load the last 70 scripts and search the older ones.

<details>
<summary>Check your answer</summary>

**A.** The serial fails question 1, but a season passes it: 400,000 tokens leave room to spare. An "ever" is global, so each script has to be read at least once. Answer B is a better search, and it may well find the bakery van. But if it finds nothing, you know only that the scene is not among 30. Answer C reads 70 scripts and leaves 1,130 to the search that failed. A question costs $30 \times 1.60 = 48$ dollars of input.

</details>

Thirty calls cost 48 dollars of input, so 25 questions a week would cost 1,200. The room now collects them, and each Friday a job asks all 25 about all 30 seasons: 750 calls, one after another, with the season cached for five minutes. By the rates of Section 7, reading a season uncached takes 160 seconds.

> **Case question 2.** In which order should the job run?
>
> - **A.** Question by question: the first through all 30 seasons, then the second
> - **B.** Season by season: all 25 questions about the first, then the next season
> - **C.** Either way, because it is the same 750 calls with the same cache

<details>
<summary>Check your answer</summary>

**B.** Each season is written once, for $400{,}000 \times 5 / 10^6 = 2.00$ dollars, and read 24 times at 0.08. That is 3.92 dollars a season and 117.60 of input for the job. In order A, the job comes back to a season only after 29 others. At 160 seconds each, that is more than an hour, and the entry has long expired. All 750 calls would write, for 1,500 dollars, more than with no cache at all.

</details>

First you test the job on facts that the room knows. It finds 38 of 40 scenes that show the fact outright. Where two scenes of a season must be combined, it gets 23 of 40 right. Then come the first replies.

> **Case question 3.** A person who knows the serial has time for one of them. Which needs that person most?
>
> - **A.** "Yes. Paul has been in hospital, in episode 655."
> - **B.** "None found: no scene shows Martha with a cigarette."
> - **C.** "None found: nobody who knew of the shop's debts has ever warned Martha."

<details>
<summary>Check your answer</summary>

**C.** It has to combine who knew with who spoke to Martha, and there your job gets little more than half right. It also crosses seasons, and no single call saw two of them. Answer A needs no expert: anybody can open episode 655 and look. Answer B is the kind of search in which the job found 38 of 40. It can still be wrong, so the reply says "none found", and not "never".

</details>

<details>
<summary>Close the case</summary>

Keep RAG for the local questions, and let a router send each "ever" to the Friday job. The job runs season by season, cites the episode for each scene, and never says "never". Questions that join facts across seasons go to a person, or into a table of who knew what and when, if the room keeps asking them. The first Friday finds the bakery van in episode 214. It also finds episode 902, in which Martha says that she will never drive in snow again. The driving lesson now has a story.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Loading a corpus without a cache, or with one that nobody reads in time.
2. Taking a needle score for a measure of reasoning.
3. Building a search over a small, stable corpus that you could load.
4. Loading everything because the search was never repaired.
5. One route for all queries, or one score for all routes.
6. Reading "not among the chunks" as "never".

---

## Further reading

- Hsieh, C.-P. *et al.*, *["RULER: What's the Real Context Size of Your Long-Context Language Models?"](https://arxiv.org/abs/2404.06654)* (NVIDIA, 2024): Table 3.
- Kuratov, Y. *et al.*, *["BABILong: Testing the Limits of LLMs with Long Context Reasoning-in-a-Haystack"](https://arxiv.org/abs/2406.10149)* (NeurIPS 2024 Datasets and Benchmarks), the successor to *["In Search of Needles in a 11M Haystack"](https://arxiv.org/abs/2402.10790)* (2024).
- Bai, Y. *et al.*, *["LongBench: A Bilingual, Multitask Benchmark for Long Context Understanding"](https://arxiv.org/abs/2308.14508)* (ACL 2024).
- Vodrahalli, K. *et al.*, *["Michelangelo: Long Context Evaluations Beyond Haystacks via Latent Structure Queries"](https://arxiv.org/abs/2409.12640)* (Google DeepMind, 2024): MRCR and its sibling tasks.
- Bertsch, A. *et al.*, *["Oolong: Evaluating Long Context Reasoning and Aggregation Capabilities"](https://arxiv.org/abs/2511.02817)* (2025, revised October 2026): Table 2.
- Gemini Team, Google, *["Gemini 1.5: Unlocking multimodal understanding across millions of tokens of context"](https://arxiv.org/abs/2403.05530)* (2024): the needle results to 10 million tokens.
- Google, *["Long context"](https://aistudio.google.com/docs/long-context)*, and Anthropic, *["Models overview"](https://platform.claude.com/docs/en/models/overview)*, *["Context windows"](https://platform.claude.com/docs/en/build-with-claude/context-windows)*, *["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing)* and *["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)* (consulted 24 December 2026).
- Anthropic, *["Long context prompting for Claude 2.1"](https://claude.com/blog/claude-2-1-prompting)* (December 2023).

---

## What to read next

- **[Post 26 - The modern agentic workflow](ctx-026):** coding agents make this decision again and again in one session.
- **[Post 20 - Evaluation](ctx-020):** the golden set and the gate behind question 4 and each route.
