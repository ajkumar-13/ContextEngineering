# 20 - Evaluation

> **TL;DR.** You change one line of a prompt, the bad answer turns good, and somewhere else a good answer turns bad. How do you know that an application built on a large language model (LLM) got better? This post builds the measurement: a pyramid of tests, a fixed set of questions, and a gate that can stop a change. We send three changes through the gate, and then we test the judge.

![A pyramid of four tiers from unit at the base to online at the top, each with what it checks and when it runs; the three offline tiers sit behind a CI gate on a golden set, and online incidents flow back into the golden set.](diagrams/00-hero-evaluation.svg)

*CI is continuous integration, the checks that run on every proposed change. What goes wrong online comes back as a new case.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Test in four tiers.** Unit, component, end-to-end and online, each scored by the cheapest method that can judge it: a deterministic check, an LLM judge, or a person.
- **The golden set is the asset.** Fifty carefully labelled cases beat a thousand noisy ones, by the author's rule of thumb.
- **A gate that passes can hide broken answers.** In our run, a change kept the score at 0.750, broke two answers and repaired two others.
- **The size of the set limits what the gate can see.** On twenty cases, one answer moves the score by 0.05, and the score itself typically sits nearly 0.1 away from the score on all traffic.
- **Faithful is not the same as true.** Faithfulness compares an answer with the retrieved text, and the text can be out of date.
- **Judges have habits.** In a 2023 study, GPT-4 kept its verdict in only 65.0% of close pairs when the two answers swapped places.
- **Every incident becomes a case,** so that the same fault cannot return unseen.

**Have ten minutes?** Read [Section 4](#4-the-minimum-harness) for the gate, [Section 6](#6-the-four-llm-judge-failure-modes) for the judge, and [the case file](#case-file-the-music-library) to use both.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 11 - RAG in depth](ctx-011).
>
> **Safe to skip?** Yes, if a golden set, a judge calibrated against human labels and a CI gate already guard every change to your system.
>
> **After reading, you will be able to:**
>
> - Place a check on the four-tier evaluation pyramid and pick its metric family (deterministic, LLM judge or human) and its scoring shape (absolute or pairwise).
> - Wire a regression gate on a golden set that blocks a pull request when a metric drops by more than its tolerance, and read which cases flipped.
> - Define faithfulness, answer relevancy, context precision and context recall, and say which inputs each needs and what failure each catches.
> - Recognise position bias, verbosity bias, self-preference and rubric drift in an LLM judge, and apply the mitigation for each.
> - Choose the online signals to watch and turn each production incident into an offline fixture.

---

## 1. The question: what turns changing a system into improving it?

A choir, which we invented, has an assistant for its music library. In September it tells a soprano to buy an edition of Mozart's Requiem that is out of print. So somebody adds a line to its prompt: "Always offer the newest edition." The ticket is closed.

In November the conductor says "From letter F, please," and half of the altos start on another page. They borrowed their parts in October, and in the newest edition the rehearsal letters stand in other places.

Was the assistant better in October than in August? Nobody can say. Somebody saw a bad output and edited the prompt. That case was fixed, and others broke unseen. (A new rule can also contradict an older one, as in Section 6 of [post 14](ctx-014).) [Post 06](ctx-006) names what breaks. Only a measurement before and after a fix says whether it was cured.

So every component gets a fixed test set, a metric, and a gate that acts on the metric. [Post 11](ctx-011) sketched this for retrieval and post 14 for a system prompt. Here we build one harness for both. It is the discipline of automated tests, with one difference: a model's output varies between runs and rarely has one correct wording. So we need scores, tolerances and, where no comparison of strings will do, a judge.

---

## 2. The four-tier evaluation pyramid

We say "tier" here, because "layer" means one of the six layers of the window.

**Unit.** The deterministic code around the model: chunkers, parsers, schema validators, the prompt assembler. These are ordinary tests (pytest, Jest), run on every commit.

**Component.** Each piece that uses a model, or ranks for one, scored alone. Run on every pull request that touches the component:

- a retriever by recall@N, the share of the relevant chunks among its top N;
- a reranker by precision@k, the share of its top k that is relevant, or by nDCG@5 (normalised discounted cumulative gain over the top 5), which rewards relevant items placed higher;
- an intent classifier by its agreement with human labels;
- a prompt block with free-text output by a judge.

**End-to-end.** The full pipeline on real questions. Is the answer right, does it cite a real source, was the right tool called? Each case costs more, so there are fewer: 50 to 200 by the author's rule of thumb (illustrative). Run on every pull request that touches what the answer depends on.

**Online.** Production traffic and its signals (Section 7). This is the source of truth, and the slowest loop.

End-to-end tests alone cannot tell you which component broke. Unit tests alone let you ship components that pass one by one and fail together.

### The golden set

The two middle tiers rest on a **golden set**: a fixed, human-checked collection of inputs with their expected outputs. These can be questions with the passages that should come back, or tasks with the answer, its source and the tool call.

Let it grow from real failures, and keep it small and reviewed. In the author's experience, fifty carefully labelled cases catch more regressions than a thousand noisy ones, because a wrong label fails a good change. Label each case by its answer phrase and not by a chunk id, so that a new chunker cannot move the labels (post 11, Section 6). The golden set is the asset, and the harness is replaceable.

> **Watch out.** If you write rules while looking at the golden cases, you will score well on the golden cases. That says too much about new traffic, as [post 17](ctx-017) admits for its own router. Keep a held-out slice that nobody tunes against.

---

## 3. The three families of metrics

Who gives the score?

![A table of the four tiers by the three metric families, an example in each cell: deterministic checks at every tier, the judge from the component tier up, people labelling the golden set, calibrating the judge and giving feedback online.](diagrams/01-metric-families.svg)

**Deterministic.** An exact match, a valid JSON (JavaScript Object Notation) schema, a regular expression, a citation that exists, recall@N against labelled passages. Cheap, repeatable and narrow: use such checks wherever the right answers can be written down.

**LLM judge.** A second model grades the output against a **rubric**, a written description of what counts as good. That is far cheaper than human labels, and noisier than a deterministic check, because the same output can score differently on two runs. [Zheng et al. (2023)](https://arxiv.org/abs/2306.05685) found that GPT-4 as a judge agreed with human preferences over 80% of the time, ties left out. Humans agreed with each other about as often. With its faults managed (Section 6), the judge carries the end-to-end tier.

**Human.** A person labels outputs against the rubric. This is the slowest and most expensive family, and the only ground truth for subjective qualities such as tone and helpfulness. Its main job is **calibration**: people and the judge label the same sample, fifty to a hundred outputs per release (illustrative), and you see whether they still agree.

### One answer or two?

**Absolute scoring** rates one output alone: "faithful: yes or no", "helpfulness: 1 to 5". **Pairwise scoring** shows two outputs and asks which is better, as Chatbot Arena does with human voters ([Chiang et al., 2024](https://arxiv.org/abs/2403.04132)).

Absolute results "may become unstable, as absolute scores are likely to fluctuate more than relative pairwise results if the judge model changes", write Zheng et al. The number of possible pairs, though, grows quadratically with the candidates.

> **Tip.** Choose between two variants pairwise, and guard the winner with absolute scores. A regression gate needs a number for each output, to compare today's mean with a saved one.

---

## 4. The minimum harness

You need fixtures (saved test cases) for each tier, versioned judge prompts, and a runner. Which runner matters less than having one. The author's estimate for a first setup is one engineering week (illustrative).

<details>
<summary>Show a starter layout and four runners</summary>

One folder per tier, with illustrative counts:

```text
fixtures/
  unit/
    test_chunker.py            # pytest
  component/
    retriever_questions.yml    # 100 questions -> expected passages
  end_to_end/
    support_tasks.yml          # 50 tasks with answer, source, tool call
  judge_prompts/
    faithfulness_v3.md
```

The runners, by their own documentation (consulted 23 December 2026):

- **promptfoo** is made for prompts. It shows "matrix views" of outputs across prompts and inputs, with deterministic assertions (`contains`, `regex`, `is-json`) and model-assisted ones (`llm-rubric`).
- **Ragas** scores a pipeline for retrieval-augmented generation (RAG) with the metrics of Section 5, from the fields `user_input`, `response`, `retrieved_contexts` and `reference`.
- **DeepEval** "plugs into Pytest" and [lists](https://deepeval.com/docs/metrics-introduction) RAG, agent and safety metrics.
- **LangSmith**, by LangChain, runs evaluators over datasets before you ship and over production traffic after.

Or write your own on pytest, like the small package `evalkit` that comes with this post.

</details>

### The gate

Score the main branch and save the result, the **baseline**. Then CI scores each pull request on the same cases, and [`gate.py`](codebox) compares:

```python
for name, base in baseline.items():
    cur = current.get(name)
    if cur is None or not base - cur <= tolerance + 1e-9:
        regressions[name] = (base, cur)
```

A metric that falls by more than its tolerance fails the gate. So does one that is missing or no number (NaN), hence the `not`. The tolerance is an absolute drop, by default 0.05. Set yours for each metric. A failed gate exits non-zero, and the pull request cannot merge if your repository requires the check.

<details>
<summary>Show a sketch of the CI job</summary>

```yaml
# .github/workflows/eval.yml (sketch)
on: pull_request
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - run: pytest tests/unit
      - run: python eval/run.py end_to_end
      - run: python eval/check_regression.py   # exits non-zero on a regression
```

</details>

### Three changes meet the gate

[`eval_gate.py`](codebox) runs this gate on post 11's toy pipeline. There, a word search (BM25, Best Matching 25) and a trigram ranker search chunks that carry their headings as headers, and reciprocal rank fusion merges the lists. The golden set is post 11's ten questions and ten more over the same four documents. Two scores:

- `context_recall@3` is the share of a case's relevant chunks in the top 3, averaged over the cases.
- `answer_match` asks whether the answer contains the gold phrase, ignoring case and spacing. No model runs offline, so the text of the top chunk stands in for the answer.

The baseline scores 0.950 and 0.750. Our first change removes BM25.

> **Predict first.** The gate passes, and `answer_match` is still exactly 0.750. How many of the twenty answers went from right to wrong, or from wrong to right?
>
> - **A.** None
> - **B.** Three
> - **C.** Four

<details>
<summary>Check your prediction</summary>

**C.** Two answers broke (cases g02 and g07), and two others were repaired (g04 and g05). A mean stays the same whenever gains and losses cancel, so any even number up to ten was possible (only five answers were wrong to begin with). Three was not: an odd number of flips always moves the score. A is the natural reading of an unchanged score, and here it would hide two answers that the change broke.

</details>

The other changes remove the headers, and then both:

![Drops from the baseline in recall and answer match, against a tolerance line at 0.05. BM25 dropped: 0.025 and 0, passes. Headers dropped: 0.075 and 0.05, blocked. Both dropped: 0.15 and 0.05, blocked.](diagrams/02-gate-run.svg)

*One case in twenty sits exactly on the line, and passes.*

<details>
<summary>Show the script's output</summary>

```text
golden set: 20 cases (10 from post 11, 10 added), 17 chunks
run                  context_recall@3  answer_match  gate, tolerance 0.05
baseline (post 11)              0.950         0.750  saved
BM25 dropped                    0.925         0.750  pass
headers dropped                 0.875         0.700  blocked by context_recall@3
both dropped                    0.800         0.700  blocked by context_recall@3
BM25 dropped: recall fell on g02 g07, rose on g06; match fell on g02 g07, rose on g04 g05
headers dropped: recall fell on g03 g17; match fell on g07 g14, rose on g05
both dropped: recall fell on g04 g07 g17; match fell on g02 g07, rose on g05
one case on 20 moves a score by 0.050
one-case drops of 20 blocked by cur < base - 0.05: 0.20, 0.40; by check_regression: none
```

</details>

Without the headers, recall falls by 0.075, because cases g03 and g17 lose some or all of their passages. That blocks the change. `answer_match` falls by exactly 0.05, one net case, and that metric passes. The size of the set decides how small a loss the gate can see. So print the cases that fell, and read them before you merge, also when the gate is green.

> **Watch out.** A tolerance equal to one case leaves the decision to floating point. Of all twenty one-case drops, the simpler test `cur < base - 0.05` blocks those from 0.20 and 0.40 and passes the rest, because 0.20 minus 0.05 comes out slightly above 0.15. Our gate allows $10^{-9}$ for rounding and blocks none. If a metric scores each case 0 or 1, set its tolerance between multiples of $1/n$, such as 0.075 for twenty cases (illustrative).

### Keeping it affordable

Without a cost cap, the team runs the evaluation less and less, until the gate is optional. So cache model calls by a hash of prompt, model and parameters, and a repeated fixture costs nothing. Pull requests run a subset, say 50 of 200 end-to-end tasks (illustrative), the nightly job runs all, and a release adds a human sample.

---

## 5. The retrieval metrics (Ragas)

Ragas began as a paper ([Es et al., 2023](https://arxiv.org/abs/2309.15217)) with three metrics that need no reference answer: faithfulness, answer relevance and context relevance. We use four from the library's documentation (["Available metrics"](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/), consulted 23 December 2026). Two judge the answer:

- **Faithfulness** "measures how factually consistent a response is with the retrieved context". It is the share of the response's claims that the context supports, and it catches unsupported answers. Inputs: question, response, retrieved contexts.
- **Answer relevancy** "measures how relevant a response is to the user input". A model writes questions that the response would answer, three by default. The score is the mean cosine similarity of their embeddings to the user's question. It catches answers that drift. Inputs: question, response.

> **Predict first.** A tenor asks where Thursday's rehearsal is. The retrieved schedule says "parish hall, 19:00", and so does the assistant. But the schedule is last season's, and the choir now meets in the school. What is the answer's faithfulness?
>
> - **A.** 0, because the answer is wrong
> - **B.** 1, a perfect score
> - **C.** Unknown, because there is no reference answer

<details>
<summary>Check your prediction</summary>

**B.** The answer makes two claims, a place and a time, and the retrieved schedule supports both. Faithfulness compares the answer with the context, and not with the world, so it needs no reference, which rules out C. Answer relevancy should be high as well, because it does not judge facts. A comparison with a correct reference would show this fault.

</details>

The other two judge what was retrieved:

- **Context precision** evaluates "the retriever's ability to rank relevant chunks higher than irrelevant ones". It is the mean of precision@k at the position of each relevant chunk, and it catches good chunks ranked below noise. Inputs: question, retrieved contexts and a reference answer. A variant, context utilisation, takes the response in place of the reference.
- **Context recall** "measures how many of the relevant documents (or pieces of information) were successfully retrieved". With a judge, it is the share of the reference answer's claims that the retrieved context supports. It catches missed evidence, and it always needs a reference: an answer, reference contexts, or ids. Our `context_recall@3` follows the ID-based variant, which needs no model.

> **Good to know.** Irrelevant chunks *behind* the last relevant one do not lower context precision. One good chunk in front of nine useless ones scores 1. For that noise, use the plain precision@k of [post 09](ctx-009).

Two deterministic checks complete a RAG dashboard: **citation validity** (every cited source was retrieved) and **citation presence** (the answer cites at least one).

### How small a drop can you believe?

Every judged metric has a **noise floor**, the spread between runs of the unchanged harness on the same cases. A smaller drop cannot be told from a second roll of the dice, so measure the floor with several runs and set the tolerance above it.

> **Watch out.** Switch the cache off first. With it on, every rerun returns the stored verdict, and the floor reads as zero.

The size of the set adds a second limit. On $n$ cases, one flipped answer moves a mean by $1/n$. And post 11's standard error, $\sqrt{p(1-p)/n}$, says how far a score on the set typically sits from the score on all traffic. For a random sample with $n = 20$ and $p = 0.75$ it is about 0.097, nearly two cases. So a small drop on twenty cases says that these twenty got worse, and little about traffic.

---

## 6. The four LLM-judge failure modes

Zheng et al. gave the approach its name ("We call this approach 'LLM-as-a-judge'") and examined its limits. Three of our four failure modes are theirs, and we add rubric drift.

> **Predict first.** GPT-4 compares two similar answers to the same question. Then the answers swap places, and it judges again. How often does it stand by its verdict?
>
> - **A.** About two times in three
> - **B.** About nine times in ten
> - **C.** Practically always, because the answers are the same

<details>
<summary>Check your prediction</summary>

**A.** In 65.0% of cases (Table 2). In another 30.0% it favoured whichever answer came first. The test is a hard one: the paper notes that the answers are sometimes indistinguishable even to humans. But a fair judge would then call a tie both times, and not change its mind with the seating.

</details>

![Two charts from Zheng et al. 2023. Verdict kept after a swap, in percent: Claude-v1 23.8, GPT-3.5 46.2, GPT-4 65.0, GPT-4 with few-shot examples 77.5. Padded answer preferred: Claude-v1 and GPT-3.5 91.3, GPT-4 8.7.](diagrams/03-judge-biases.svg)

*Judges of 2023. Repeat both tests on yours.*

**Position bias.** In pairwise judging, the judge favours one position. The paper used the 80 first-turn questions of its benchmark, MT-bench. Claude-v1 was consistent in 23.8% and favoured the first answer in 75.0%. The paper's conservative approach judges both orders. Only an answer that wins both has won, and the rest are ties. Absolute scoring avoids the problem. Few-shot examples raised GPT-4's consistency to 77.5%, at the price of a longer prompt.

**Verbosity bias.** The judge favours a longer answer that is not better. In the paper's "repetitive list" attack, 23 answers were padded with a rephrased copy of their own list. The padded answer won in 91.3% of cases with Claude-v1 and GPT-3.5, and in 8.7% with GPT-4 (Table 3). Tell the rubric to ignore length, and test your judge on padded answers.

**Self-preference.** The judge favours answers from its own model. The paper calls it self-enhancement bias. Compared with human votes, GPT-4 gave itself a 10% higher win rate and Claude-v1 25%, but the authors conclude that their limited data cannot determine whether the bias exists. A judge from another model family, or several judges averaged, is cheap enough to use on suspicion.

**Rubric drift.** Over months, the judge's reading of the rubric moves away from what "good" meant at calibration. The judge model is upgraded, its prompt edited, the mix of cases shifts. The paper does not measure this. Version the judge's prompt and model like code, and score a human-labelled sample again on a schedule.

> **Find the mistake.** One pull request makes the system prompt stricter about sources and the judge's rubric clearer. Its author reports: "Faithfulness rose from 0.81 to 0.88. The new prompt works." (Illustrative.)

<details>
<summary>Show the mistake</summary>

**The ruler changed together with the thing it measures.** The old baseline was scored with the old rubric, so the two numbers do not compare. A milder reading of the rubric could explain the whole rise. Change one at a time. When the judge changes, first score the saved baseline's answers again with the new judge, and then compare.

</details>

The paper also found weak grading of maths and reasoning, and a remedy. When GPT-4 wrote its own reference answer first, it failed on 3 of 20 maths judgements and not on 14 (Table 4).

> **Watch out.** A judge can fail without an error. On Claude Sonnet 5.6, adaptive thinking is always on and counts towards `max_tokens`. Allow four tokens for a one-digit verdict, and the text may never come. Code that reads "no text" as 0 then reports a collapse that never happened. Check `stop_reason` before you use a verdict.

---

## 7. Online evaluation

Users ask what no golden set contains. Watch these signals:

- **Task completion.** Did the user get what they came for? Record it where a workflow has a success state. Elsewhere, use end-of-session labels, or a judge over sampled transcripts.
- **Explicit feedback.** Thumbs up and down are cheap, sparse, and given only by users who choose to: a smoke alarm, and not a primary metric.
- **Refusal rate.** A sudden jump can mean that a new rule fires too often.
- **Cost per session.** A rise may point at a context bug: bloat, repeated retrieval, sub-agent loops. [Post 22](ctx-022) traces it.
- **Latency at the 95th percentile (p95).** An average hides the slowest request in twenty.

One rule joins the tiers: **every online incident produces an offline fixture.** The case stays in the golden set, so the same bug cannot return unseen.

---

## 8. What changes once evaluation exists

A prompt edit becomes an ordinary diff that passes or fails. A rewritten pipeline is checked case by case, and a new engineer gets feedback from one CI run. The price is the setup week and perhaps twenty minutes on each pull request (illustrative). The alternative is to ship on a guess.

---

## 9. Make it run

The [code panel](codebox) holds `evalkit`. Its offline core needs no other library: `load_golden_set`, `score_run`, `check_regression`, `recall_at_k` and `answer_match`. [`test_evalkit.py`](codebox) has 15 tests.

[`judge.py`](codebox) is a scaffold for a faithfulness judge on Claude Sonnet 5.6. It needs a key for the model's API (application programming interface), so it is not run here.

---

## Case file: the music library

The choir's assistant is yours now. You have 25 golden questions and a judge that gives each answer 0 or 1 for faithfulness. (All numbers are invented.) You run the unchanged suite five times, with the cache off: 0.84, 0.88, 0.80, 0.84, 0.88. The baseline will be a single run.

> **Case question 1.** Where do you set the tolerance for faithfulness?
>
> - **A.** At 0.04, because a strict gate is a safe gate
> - **B.** At 0.06, halfway between one case and two
> - **C.** At 0.10, halfway between two cases and three

<details>
<summary>Check your answer</summary>

**C.** One case is 1/25 = 0.04. If the saved run scored 0.88, an unchanged suite that scores 0.80 has dropped by 0.08, two cases. With A or B, that pull request fails, and after a few such alarms nobody listens to the gate. C is coarse, and two answers that really broke will pass. So read the flipped cases, and add more cases.

</details>

A volunteer has written a new system prompt. On each of the 25 questions, a judge sees its answer first and the old one second, and has to name a winner. The new prompt wins 19 to 6. You swap the order, and the old prompt wins 17 to 8.

> **Case question 2.** What do you tell the volunteer?
>
> - **A.** Neither prompt has been shown to be better.
> - **B.** The new prompt is better, with 27 of 50 verdicts.
> - **C.** The old prompt is better, because the second run corrects the first.

<details>
<summary>Check your answer</summary>

**A.** The new prompt fell from 19 wins to 8 when it lost the first place, so in at least 11 of 25 questions the verdict went with the position. Count only wins that survive the swap, and the result is at most 8 to 6, with the rest tied. A lead of two in 25 questions shows nothing. The 27 in answer B is a lead of four verdicts, while at least 22 of the 50 followed the position. The second run is no better than the first, because it has the same bias the other way round.

</details>

Then an incident: the assistant told a school that it could perform a folk song freely, "because the composer is unknown". The arrangement is from 1998, and the library's rights sheet says "ask the publisher". You repair the retrieval.

> **Case question 3.** What do you add to the golden set?
>
> - **A.** The question, with the repaired assistant's reply as the expected answer
> - **B.** The question, with the phrase "ask the publisher" and its source, checked by the librarian
> - **C.** Two hundred variants of the question, written and labelled by a model

<details>
<summary>Check your answer</summary>

**B.** A golden label has to come from somebody who knows, and a short phrase survives more rewordings than a whole reply. In A, the system under test writes its own label, and any new wording would fail the match. In C, nobody has read the labels, and each wrong one fails a good change.

</details>

<details>
<summary>Close the case</summary>

Set the tolerance to 0.10, read every flip, and let the set grow. Keep the old prompt until one of the two wins from both seats. The rights question stays in the golden set for good. So does one more: "Which Requiem do I borrow?" The expected answer is the edition that the choir already sings from.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. No golden set, so every discussion of quality is anecdote.
2. Only end-to-end tests, which cannot say which component broke.
3. A green gate, and nobody who reads the cases that fell.
4. A judge without calibration, or one that changes together with the system.
5. A model that judges its own answers, when another family would remove the doubt.
6. No cost cap, until the team stops running the evaluation.

---

## Further reading

- Zheng, L. *et al.*, ["Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena"](https://arxiv.org/abs/2306.05685) (NeurIPS 2023): Tables 2 to 4.
- Chiang, W.-L. *et al.*, ["Chatbot Arena: An Open Platform for Evaluating LLMs by Human Preference"](https://arxiv.org/abs/2403.04132) (ICML 2024).
- Es, S. *et al.*, ["Ragas: Automated Evaluation of Retrieval Augmented Generation"](https://arxiv.org/abs/2309.15217) (EACL 2024 demo).
- Liu, Y. *et al.*, ["G-Eval: NLG Evaluation using GPT-4 with Better Human Alignment"](https://arxiv.org/abs/2303.16634) (EMNLP 2023).
- Saad-Falcon, J. *et al.*, ["ARES: An Automated Evaluation Framework for Retrieval-Augmented Generation Systems"](https://arxiv.org/abs/2311.09476) (NAACL 2024).
- Documentation of [Ragas](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/), [promptfoo](https://www.promptfoo.dev/docs/intro/), [DeepEval](https://deepeval.com/docs/getting-started) and [LangSmith](https://docs.langchain.com/langsmith/evaluation) (consulted 23 December 2026).

---

## What to read next

- **[Post 21 - Structured output and guardrails](ctx-021):** checks that enforce on every response what this harness measures offline.
- **[Post 22 - Observability, tracing, and cost](ctx-022):** the traces that turn online incidents into golden cases.
