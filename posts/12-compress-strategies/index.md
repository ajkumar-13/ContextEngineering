# 12 - Compress strategies

> **TL;DR.** A long conversation with an assistant has to be shortened sooner or later, and whatever you take out, some later turn may need. In this post we compare six ways to do it, count the facts that each one loses, and build a policy that says when to shorten what. The size of the cut tells you little about the damage, and not much about the bill either.

![Input-budget usage over 110 turns of one simulated session. Without compression it passes the budget at turn 31; summarising alone needs four summaries, at turns 30, 56, 83 and 108; clearing tool results at the 80 percent trigger first postpones the only summary to turn 98.](diagrams/01-usage-and-triggers.svg)

*One long session under three policies. Each summary rewrites what was said, so the fewer it needs, the better.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **The size of the cut says little about the loss.** On our toy data, two kinds of windowing removed about 56 percent of the tokens. One kept 12 of 22 key facts, the other 20.
- **Clear tool results first.** The call can often be repeated, and clearing rewrites no message. In our simulation it postponed the only summary to turn 98, where summarising alone needed four.
- **A summary keeps what its prompt names.** What was said "by the way" is lost first.
- **Measure the triggers against a budget that you choose.** Eighty percent of a million-token window may never come, and until then you pay for every token.
- **Every pass breaks the prompt cache behind its first change.** On Claude Sonnet 5.6, our first clearing pass makes the next call almost 18 times as expensive for the history, and needs about 56 more calls to earn that back. Over the whole session, clearing first costs more than summarising alone. What it buys is fewer lossy summaries.
- **Test with a replay set.** List the facts that later turns need, count the survivors, and read which ones are missing.
- **If exact words matter, do not compress.** Give the text to a sub-agent with a window of its own.

**Have ten minutes?** Read [Section 9](#9-the-two-triggers-80-and-95-percent) for the policy and its price, [Section 10](#10-measuring-information-retention) for the measurement, and [the case file](#case-file-the-radio-hour) to use both.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 07 - Write, select, compress, isolate](ctx-007).
>
> **Safe to skip?** Yes, if you already keep a long-running agent's history under budget with a stated policy, and can count on a replay set the facts that this policy drops.
>
> **After reading, you will be able to:**
>
> - Pick the compression technique that fits a given layer and failure mode, from the six this post compares.
> - Set a soft and a hard compaction trigger with the action each one runs, and tell `/compact` apart from `/clear` and from tool-result clearing.
> - Measure a compression policy's information retention ratio and token reduction on a replay set of key facts, and gate a summary change on it.
> - Decide when compression is the wrong answer and a task should be isolated across sub-agents instead.

---

## 1. The question: what does compression buy, and what does it lose?

Day 74 of a polar expedition. The doctor at base camp asks the assistant, which has followed every radio message since the start: "Is there anything I should know before I treat Ilse?" Nothing, it says. On day 9 she had radioed: "By the way, penicillin gives me a rash." On day 40 the assistant's history was summarised. Every sentence of the summary is true, and the rash is not in it.

Should they have kept every message? Layer 05, conversation history, grows with each turn, and nothing leaves on its own ([post 02](ctx-002)). You pay for it on every call. Liu et al. (["Lost in the Middle"](https://arxiv.org/abs/2307.03172), arXiv 2023, TACL 2024) found that models used information in the middle of a long input less reliably than at its start or end, and a long history can put the turns that matter there. So we compress long before the window is full, because the window is a ceiling and not a target ([post 04](ctx-004)).

There are two kinds of move. You can drop something, or replace it with a shorter version, which costs a model call. Lance Martin's essay ["Context Engineering for Agents"](https://rlancemartin.github.io/2025/06/23/context_engineering/) (June 2025) calls them trimming and summarisation. We split them into six techniques. Windowing, tool-result clearing and priority pruning trim. Summarisation and semantic chunking summarise. Token-level compression works below the level of whole turns.

To compare them, we use the **information retention ratio** (IRR): of a list of key facts, the fraction that a later turn can still read after the pass. It is a teaching construct of this series and not a standard metric.

---

## 2. Technique 1: windowing

**Operation.** Drop everything older than the last *N* turns or *M* tokens.

It works when the task is local: short tool-use loops, assistants that need only the recent context, interfaces that must answer fast. It breaks when a turn depends on an old one. If somebody said twelve turns ago that Alice leads the project, a window of eight turns has dropped it, and the agent may guess from the most recent name it saw.

**Token reduction (illustrative):** 50 to 90 percent, depending on the window. **Retention:** everything inside the window, nothing outside it.

Can that be repaired? A **pinned** turn stays whatever its age.

> **Predict first.** On the toy conversations of Section 10, windowing to the last six entries keeps 12 of 22 key facts, in 8,650 tokens. Now we also pin the first turn and the decisions, which adds 118 tokens. How many facts survive?
>
> - **A.** 13, in line with the extra tokens
> - **B.** 16
> - **C.** 20

<details>
<summary>Check your prediction</summary>

**C.** About one percent more tokens saves eight more facts. Facts are not spread evenly over a history. Here they crowd into the first turn, which names people and constraints, and into the decisions, while most of the tokens sit in tool results.

</details>

Pin two things:

- **The first turn.** It often carries the goal, the user's name and the constraints.
- **Important turns:** those the user marked, those the agent flagged as decisions, those in which a tool wrote to long-term memory.

Layer 01, the system prompt, is never part of the sliding window. It is sent whole on every call.

---

## 3. Technique 2: summarisation

**Operation.** Replace a span of older context with a summary written by a large language model (LLM).

It works when the gist of the past matters and the wording does not: project meetings, research over many turns, customer support. It breaks where wording matters: code, legal text, tool outputs that will be quoted again. A summary of a stack trace is useless if the agent needed the line numbers.

**Token reduction (illustrative):** 80 to 95 percent. **Retention:** it depends on the summary prompt more than on anything else. A prompt that says only "summarise" keeps whatever the model finds salient. This one names what to keep, in order, and bans filler:

```text
Summarise the conversation below for the agent that will continue it.
Preserve, in this order:
1. Decisions made, with the reasoning given.
2. Open questions and unresolved items.
3. User-stated facts and preferences.
4. Tool calls and their key results (only the conclusion, not the verbatim output).
Do NOT include politeness, recap, or filler.
Output as bullet points, <= {target_tokens} tokens.
```

The cap keeps the summary from growing back into the history that it replaced. What the summariser files under none of the four categories is lost first, such as a remark made in passing.

> **Watch out.** Keep the system prompt and the pinned turns out of the span that you summarise. Otherwise "refunds above 3,000 rupees need approval" can become "large refunds are reviewed". The rule then breaks only after the first summary, when nobody suspects it.

### What happens at the second summary

In **rolling summarisation**, one running summary takes in each new batch of turns. [`rolling_summary.py`](codebox) holds the step. The model call is passed in as a function, so any provider fits (leave extra room for a model that thinks):

```python
def fold_prompt(summary: str, new_turns: list[str], target_tokens: int = 300) -> str:
    """The prompt that folds new turns into a running summary, preserving decisions and facts."""
    prior = f"Existing summary:\n{summary}\n\n" if summary else ""
    convo = "\n".join(new_turns)
    return (
        f"{prior}New turns to fold in:\n{convo}\n\n"
        "Rewrite the summary for the agent that will continue this conversation. "
        "Preserve, in order: decisions and their reasoning; open questions; "
        "user-stated facts and preferences; tool conclusions (not verbatim output). "
        f"No politeness or filler. Bullet points, <= {target_tokens} tokens."
    )


def fold(summary, new_turns, complete, target_tokens=300):
    """complete(prompt, max_tokens) -> text is any model call; the summary it returns replaces the old one."""
    return complete(fold_prompt(summary, new_turns, target_tokens), target_tokens + 100)
```

> **Predict first.** Suppose that a fact in the summary survives each rewrite with a chance of 95 percent, independently of the others. What are its chances after ten folds?
>
> - **A.** Still about 95 percent
> - **B.** About 60 percent
> - **C.** Close to zero

<details>
<summary>Check your prediction</summary>

**B.** $0.95^{10} \approx 0.60$. Each fold rewrites the old summary too, so a fact from the first day has to survive every one of them. Real chances differ from fact to fact, but the direction holds: four summaries are more dangerous than one.

</details>

**Hierarchical summarisation** summarises turns 1 to 20, turns 21 to 40 and so on separately, and later summarises those summaries. A fact then passes through fewer rewrites, at the price of more model calls. **Structured summarisation**, one digest per topic, is semantic chunking (Section 6).

---

## 4. Technique 3: tool-result clearing

**Operation.** Once the agent has used a tool result, keep a note of what it took and drop the body.

A web search returns, say, 8 KB of snippets (an illustrative size). The agent picks two addresses, fetches them and moves on. The 8 KB stay in layer 05 and are sent again on every later call. A note such as `[search results: 2 URLs selected, see fetch outputs]` does the same job, and if the snippets are needed again, the call can be repeated.

**Token reduction (illustrative):** 70 to 95 percent of the tool-result tokens, which can be the largest share of a long agent run. **Retention:** close to complete, if the note records what the agent took and the call can be repeated.

> **Find the mistake.** The expedition's developer clears the result of every tool that only reads. "An ice report has no side effects, so if we need it again, we ask again." On day 60 somebody wants to know why the team turned back on day 12.

<details>
<summary>Show the mistake</summary>

**Asking again brings today's ice, not that of day 12.** That a call does no harm is not enough. It must also give the same answer. For a reading that changes, the note has to hold the values on which the decision rested, with their date.

</details>

**The principle:** results that are deterministic and cheap to fetch again are safe to clear. Expensive, changing or stateful results (a payment, a write, a call billed per request) are summarised, so that a record survives.

> **Watch out.** Clear a payment confirmation like a search result, and later the agent cannot tell whether the payment went through, and may pay again.

---

## 5. Technique 4: priority pruning

**Operation.** Give each entry a priority class as it arrives. When over budget, sort by class and then by age, and trim from the lowest class until the budget fits.

This suits requests whose parts differ clearly in importance. Four classes are a default:

| Class | Contents | Trim policy |
|---|---|---|
| **P0** | System prompt, identity, hard rules | Never trim |
| **P1** | Last three user turns, the current goal | Never trim until the budget cannot be met otherwise |
| **P2** | Older history; retrieved chunks beyond the top three | Trim after P3 |
| **P3** | Stale tool results, expired memory entries | Trim eagerly; clear by default |

"Top three" means the highest-scoring chunks in layer 04, which retrieval-augmented generation (RAG) fills ([post 11](ctx-011)).

**Token reduction (illustrative):** 20 to 60 percent, depending on how far down the classes you go. **Retention:** everything in the classes kept, nothing in those trimmed.

> **Watch out.** Pruning is blind inside a class. Pruned to fit 15 percent of its size, our toy replay set lost older P2 messages oldest first, decisions included, and kept 16 of 22 key facts. Promote decisions to P1.

Let pruning trim by default, and keep summarisation for when even trimming P2 cannot meet the budget.

---

## 6. Technique 5: semantic chunking

**Operation.** Group the history by topic, summarise each topic on its own, and put these summaries in place of the turns.

A coding session went from authentication to billing to an interface bug. Three topic summaries serve it better than one in order of time, because facts about one subject stay together. The technique breaks when the topics are tightly intertwined, and a short session does not need it.

**Token reduction (illustrative):** 80 to 95 percent. **Cost:** the highest on this list, a clustering pass and then a summary call per topic. So keep it for long sessions, where many later turns share the cost.

A simple version runs every *N* turns. It embeds each turn, clusters the embeddings (HDBSCAN, agglomerative clustering, or k-means with a sensible number of clusters *k*), and summarises each cluster with the prompt of Section 3.

> **Good to know.** The same name is used in document ingestion, for splitting a document at topic boundaries before it is indexed. Here it is applied to the history.

---

## 7. Technique 6: token-level prompt compression (LLMLingua, RECOMP)

This technique deletes single words that the model can do without. What remains is no longer fluent for a human, and a model can still use it.

- **LLMLingua** (Jiang et al., EMNLP 2023) lets a small language model score tokens by perplexity, roughly how surprising each one is, and drops the predictable ones. Its abstract reports "up to 20x compression with little performance loss" on four datasets.
- **LLMLingua-2** (Pan et al., Findings of ACL 2024) trains a small encoder to decide for each token: keep or drop. The training data was distilled from a larger LLM. The authors report that it runs 3 to 6 times faster than earlier prompt compressors, and that it speeds up the whole call by 1.6 to 2.9 times at compression ratios of 2 to 5.
- **RECOMP** (Xu, Shi and Choi, arXiv 2023) is made for retrieved documents. An *extractive* compressor selects useful sentences, and an *abstractive* one writes a short synthesis. The authors report compression to as little as 6 percent of the length with minimal loss, on language modelling and question answering.

These figures hold for the papers' own benchmarks. Measure your traffic, and count the compressor's time and cost.

Token-level compression suits long, fixed context that is sent many times: retrieved documents, blocks of few-shot examples, long instructions. It does not suit text that a human reads or quotes, nor short prompts, where the compressor costs more than it saves.

> **Watch out.** Do not run a compressor over the system prompt on every call. If its output varies, the prefix never matches the cached one ([post 05](ctx-005), Section 4). Cache-read tokens fall to zero, and the bill can rise although the prompt got shorter. Compress the stable part once, review it, and cache the result.

---

## 8. Two Claude Code commands: `/compact` and `/clear`

Claude Code, Anthropic's coding agent, offers two of these techniques as commands (["Commands"](https://code.claude.com/docs/en/commands) and ["How Claude Code works"](https://code.claude.com/docs/en/how-claude-code-works); all pages in this section were consulted on 23 December 2026).

- **`/compact [instructions]`** frees context "by summarizing the conversation so far". You can give it a focus, such as `/compact focus on the API changes`, or add a "Compact Instructions" section to the project's `CLAUDE.md`.
- **`/clear`** starts "a new conversation with empty context". `/resume` brings the old conversation back. This is windowing with a window of zero.

Neither is tool-result clearing, which leaves the conversation in place.

Claude Code also compacts on its own, near a limit that `/autocompact` adjusts. On current models with a million-token window, that limit is 400,000 tokens by default, and compaction runs at about 367,000 (["Model configuration"](https://code.claude.com/docs/en/model-config)). The documentation warns that "detailed instructions from early in the conversation may be lost".

### The same operations in an API

For your own agent, the provider's application programming interface (API) can do part of the work:

| Operation | Feature | When it runs |
|---|---|---|
| Tool-result clearing | Anthropic's ["Context editing"](https://platform.claude.com/docs/en/build-with-claude/context-editing), in beta: `clear_tool_uses_20250919` | by default above 100,000 input tokens; the three most recent tool uses stay |
| Summarisation | Anthropic's ["Compaction overview"](https://platform.claude.com/docs/en/build-with-claude/compaction), in beta | on request, or at a threshold, by default 150,000 input tokens |
| Compaction | OpenAI's ["Compaction"](https://developers.openai.com/api/docs/guides/compaction) in the Responses API | on request, or at the threshold you set |

**On Claude Opus 5.6 and Sonnet 5.6, clear on the server.** If your own code changes earlier messages, the thinking blocks after them become invalid, and sending those back gives a 400 error ([post 18](ctx-018)).

> **Tip.** Anthropic returns its summary as text, so you can look for a missing fact. OpenAI's compacted item is "opaque and not intended to be human-interpretable". There, test by asking the next turn's question.

---

## 9. The two triggers: 80 and 95 percent

A policy needs two thresholds, each with an action. Both are shares of the **input budget**, the input tokens that you choose to spend per call. Both numbers are illustrative.

- **At 80 percent, the soft trigger.** Clear stale tool results and prune class P3, oldest first, until the input is under 60 percent. No model is called.
- **At 95 percent, the hard trigger.** Summarise the older part, as a whole or by topic, and keep the most recent turns verbatim. The agent tells the user that it is compressing, and the original turns go to a separate log.

> **Find the mistake.** A team moves its agent from a model with a 200,000-token window to Claude Sonnet 5.6, with a million. It sets both triggers to 80 and 95 percent of the new window, and reports: "Whole sessions run without a single summary. Nothing gets lost any more."

<details>
<summary>Show the mistake</summary>

**The policy has been switched off.** The session that we simulate below would end at about 620,000 tokens and never reach 80 percent of a million. That last call alone would cost 1.24 dollars of input without a cache. And "nothing gets lost" is not measured: every fact is in the window, but accuracy can fall as it fills. Take the percentages of a budget that you chose, and not of what the model can hold.

</details>

[`compaction_policy.py`](codebox) replays one session against this policy. Claude Sonnet 5.6 could take 980,000 input tokens, after [post 04](ctx-004)'s output reserve of 20,000. We choose a budget of 180,000. Layers 01 to 04 take 8,300 tokens on every call, as in post 04's support agent. Each turn adds 1,400 tokens of messages and a tool result of 800 to 9,000 tokens. All sizes are illustrative.

The hero figure draws three runs. Without compression the input passes the budget at turn 31. Summarising alone holds it, at the price of four lossy summaries in 110 turns. With the soft trigger in front, the first six passes bring the input back under 60 percent. From turn 68 they miss that target, because the clearable results run out, and the one summary comes at turn 98.

<details>
<summary>Show the script's output</summary>

```text
window 1000000, output reserve 20000, input budget 180000
triggers: soft 80%, hard 95%, soft target 60%; 110 turns

none            first over budget:  31   soft passes:  0   summaries: 0 at turns []
summarise-only  first over budget:   -   soft passes:  0   summaries: 4 at turns [30, 56, 83, 108]
two-trigger     first over budget:   -   soft passes: 26   summaries: 1 at turns [98]

two-trigger policy, usage of the input budget before -> after
  soft passes that reached 60%: turns [25, 32, 38, 46, 53, 61]
  first soft pass that did not: turn 68 (82.5% -> 68.8%)
  summary: turn 98 (95.1% -> 17.8%)

input of the whole session, 5 calls a turn, warm cache, in dollars
  none             22.84
  summarise-only   10.86
  two-trigger      12.93 if the cache before each change is read, 19.23 if not
```

</details>

![Four stacked bars of the input, split into layers 01 and 02, layers 03 and 04, the messages, notes and summary of layer 05, and its verbatim tool results. At turn 25 the soft pass cuts the input from 81.8 to 59.1 percent. At turn 98 the summary cuts it from 95.1 to 17.8 percent.](diagrams/02-what-each-pass-removes.svg)

*Only the summary rewrites what was said.*

> **Tip.** Log when soft passes begin to miss their target: the hard trigger is near.

### What a pass does to the cache

A shorter prompt should be a cheaper one. Let's check that for the first soft pass, at turn 25, which cuts the history from 139,000 to 98,000 tokens.

> **Predict first.** The agent runs on Claude Sonnet 5.6 and caches its history. A cached token costs 0.10 dollars per million to read and 2.50 to write. What does the history cost on the next call, compared with no pass?
>
> - **A.** Almost 18 times as much
> - **B.** About 30 percent less, in line with the tokens
> - **C.** About the same, because the cache absorbs the difference

<details>
<summary>Check your prediction</summary>

**A.** We assume that layers 01 and 02 and the history are cached, and that the changing layers 03 and 04 are sent last. The pass starts with the oldest result, near the front, so almost nothing behind it matches the cache any more. Writing the 98,000 tokens again costs 0.245 dollars. Reading the 139,000 old ones would have cost 0.0139.

</details>

The pass starts 0.231 dollars behind, and each later call saves 0.0041. So it needs about 56 more calls, or eleven turns, to pay for itself. Without a cache, it would save 0.082 dollars on every call.

The summary at turn 98 cuts the history from 162,840 to 23,700 tokens. If its call appends the instruction to the cached conversation and writes 3,000 tokens, it pays for itself within seven calls, not counting thinking. Sent as fresh text, as in Section 3, it needs about 29.

![Two falling lines over the calls after a pass, on Claude Sonnet 5.6 with a warm cache. The soft pass of turn 25 starts 0.231 dollars behind and breaks even after about 56 calls. The summary of turn 98 starts 0.090 dollars behind and breaks even within seven.](diagrams/04-cost-of-a-pass.svg)

*Each pass taken alone. Above the zero line, it has cost more than it has saved.*

Over all 110 turns, the script puts the input at about 23 dollars without compression, 11 with summaries alone, and 13 to 19 with two triggers, depending on how much of the cache before each change can still be read. **Clearing first is not the cheapest policy here. You pay 2 to 8 dollars more for one lossy summary instead of four.**

Part of that is waste: from turn 68, our policy makes 20 small passes in 30 turns. So clear in large steps. In Anthropic's context editing, `clear_at_least` sets the smallest step that is "worth breaking your prompt cache".

---

## 10. Measuring information retention

How do you find a gap like Ilse's rash before a doctor does?

1. **Collect a small replay set.** Take real conversations, and list beside each the key facts that a later turn needs, or the right answer to its next question.
2. **Measure.** Run each conversation through the policy. Check which facts are still there, or ask the next question and score the answer. Report the IRR beside the token reduction.
3. **Gate.** If a new prompt or policy lowers the IRR by more than the noise between runs, it does not ship.

[`retention.py`](codebox) does the first two on toy data: three invented conversations with 22 key facts, counted with the `o200k_base` encoding of `tiktoken`. A fact survives when every word of it is still there. The summariser is a stand-in that follows rules and keeps what the prompt of Section 3 asks for, so its row tests that checklist and not a model. The clearing notes are written by hand and name each conclusion, so that row is a best case.

![Eight strips of the same ten-entry history, oldest left: the original, then what windowing, pinned windowing, tool-result clearing, priority pruning, summarisation, semantic chunking and token-level compression keep, removed parts dashed in red. Beside the first five, reduction and IRR: 56.6 and 55, 56.0 and 91, 87.0 and 100, 88.7 and 73, 87.7 and 95 percent.](diagrams/03-six-techniques.svg)

*Each technique removes a different part of the history.*

<details>
<summary>Show the script's output</summary>

```text
replay set: 3 conversations, 22 key facts, encoding o200k_base
technique               tokens  after reduction facts kept   IRR
windowing                19931   8650     56.6%    12 of 22   55%
windowing, pinned        19931   8768     56.0%    20 of 22   91%
tool-result clearing     19931   2598     87.0%    22 of 22  100%
priority pruning         19931   2248     88.7%    16 of 22   73%
summarisation            19931   2449     87.7%    21 of 22   95%

windowing              lost: Alice Moreno, Postgres 16, disk quota, acme-exports, 48213, damaged, 3,000, Lisbon, 12 people, Casa Azul
windowing, pinned      lost: disk quota, damaged
tool-result clearing   lost: nothing
priority pruning       lost: disk quota, acme-exports, 90 days, damaged, 3,000, WhatsApp
summarisation          lost: WhatsApp
```

</details>

Two lessons hold beyond the toy. **The token reduction does not show the loss.** Clearing, pruning and summarising each remove almost nine tenths, and lose none, six and one of the facts. **And losses are specific.** The summary lost only that a customer prefers WhatsApp, a remark that began with "By the way". One more line in the prompt repairs that.

> **Tip.** Put remarks made in passing on the list of key facts. If you list only decisions, a prompt that asks for decisions will look perfect.

For a public check, there are benchmarks such as LongBench (Bai et al., arXiv 2023, ACL 2024). The same kind of gate serves retrieval ([post 11](ctx-011)) and whole systems ([post 20](ctx-020)).

---

## 11. Picking among the six

Start with what is too large, and with the failure mode of [post 06](ctx-006) that it feeds:

| What is too large | Layer | Failure mode it feeds | Technique to try first |
|---|---|---|---|
| Tool results already read | 05 Conversation history | lost-in-the-middle; worsens a tool-storm | tool-result clearing |
| A long history, key turns in the middle | 05 Conversation history | lost-in-the-middle | summarise older turns into a brief near the start |
| Old turns on a topic the session has left | 05 Conversation history | distraction | semantic chunking, or windowing with pins |
| Two versions of one fact | 05, or 03 Memory and state | conflict | a summary that keeps only the latest decision |
| A long retrieved payload on every turn | 04 Retrieved chunks | lost-in-the-middle | RECOMP-style extraction, or pruning past the top three |
| Few-shot examples, static instructions | 01 System prompt | none; a cost problem | token-level compression, once, then cached |

By default, begin with **clearing and pruning**. They are predictable and can be on from the first release. Add **summarisation** when the conversation is too long and the gist is enough, and **semantic chunking** when several threads would lose their structure in one summary. **Token-level compression** is for large, fixed context sent many times, and **windowing** without pins only for local tasks.

Layer 06, the user instruction, is never compressed: it is the reason for the call, small and last. For distraction, a tighter select step remains the first fix, unless the session's own history distracts.

---

## 12. When compression is the wrong answer

Most compression loses something. When the task cannot afford that, keep the material out of the window in the first place: isolate it ([post 13](ctx-013)). Three signs point there.

- **The material is exact and irreplaceable:** code, legal text, financial figures, tool outputs that will be quoted. A lossy pass can corrupt them. A sub-agent whose own window holds the full text does the work and returns only the conclusion.
- **The context is really several unrelated jobs.** Compressing three threads together treats the distraction that each causes the others, without curing it. Separate windows do.
- **Somebody has to audit the result.** A summary does not say what it left out. The hand-off to a sub-agent is explicit and can be inspected.

The two go together: compress within a window, isolate across windows.

> **Watch out.** If the policy keeps losing facts on the replay set whatever you change, stop tuning the prompt and isolate.

---

## Case file: the radio hour

Back to the expedition, which is invented, like its numbers. After the affair of the rash, you are asked to approve a new compression policy. The assistant runs on Claude Sonnet 5.6.

Two summary prompts were tried on a replay set with 50 key facts:

| | Prompt P | Prompt Q |
|---|---|---|
| Token reduction | 84% | 88% |
| Key facts kept | 44 of 50 | 47 of 50 |
| Lost | six, among them the half-empty depot at marker 14, but not Ilse's rash | three: two birthdays and Ilse's rash |

> **Case question 1.** What do you approve?
>
> - **A.** Prompt Q as it is, because it is ahead on both numbers
> - **B.** Prompt P as it is, because it keeps the rash
> - **C.** Prompt Q, with the medical notes pinned outside the span that it summarises, if the replay set confirms it

<details>
<summary>Check your answer</summary>

**C.** The IRR counts each fact as one, and a birthday is not a rash. So read the list of losses and not only the ratio. B saves the rash and sends the team to a half-empty depot. What must not be lost should not depend on a summary at all. Pin it, and measure the change like any other.

</details>

The team can use the radio for one hour a day. In that hour the assistant answers about 40 calls, a minute or two apart, and then it is silent until the next day. Its history is cached with the default lifetime of five minutes. It now holds 90,000 tokens. Clearing old tool results would leave 60,000, and today's hour will push the input over the soft trigger.

> **Case question 2.** When do you run the soft pass?
>
> - **A.** In the middle of the hour, at the moment the trigger fires
> - **B.** Just before the first call of the hour
> - **C.** Not at all, because every pass breaks the cache

<details>
<summary>Check your answer</summary>

**B.** Overnight the cache has expired, so the first call has to write the history anyway: 0.225 dollars for 90,000 tokens, or 0.15 for 60,000. Run then, the pass breaks nothing, and it saves money from the first call. In the middle of the hour, it would throw away a warm cache and pay for a second write. C is a rule from a busy agent, applied to a quiet one.

</details>

Last, the organisers want a report on the accident of day 31, with the exact time and wording of 140 radio messages. The summary has two lines about that day.

> **Case question 3.** How does the assistant write it?
>
> - **A.** A sub-agent reads the original messages in the log and returns the quotations.
> - **B.** The summary's cap is raised, so that day 31 gets more room.
> - **C.** The history is compressed by tokens instead, so that every message stays.

<details>
<summary>Check your answer</summary>

**A.** Exact words are what a lossy pass cannot promise. With B, a longer summary is still a summary, and the messages have already left the history. C deletes words from the very sentences that are to be quoted. The report is possible only because somebody kept the original turns in a log.

</details>

<details>
<summary>Close the case</summary>

Approve prompt Q with the medical notes pinned, one soft pass before each radio hour, and a log of every original message. Add the rash and the depot to the replay set, because yesterday's loss is tomorrow's test. And tell the doctor to ask Ilse as well.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Judging a pass by the tokens it removes.
2. Letting a summariser rewrite the system prompt or the pinned turns.
3. Clearing a result that no second call can bring back.
4. Setting the triggers as shares of a huge window.
5. Counting the saving and forgetting the broken cache.
6. Changing a summary prompt without a replay set, or reading only its ratio.

---

## Further reading

- Anthropic, Claude Code documentation: ["How Claude Code works"](https://code.claude.com/docs/en/how-claude-code-works), ["Commands"](https://code.claude.com/docs/en/commands) and ["Model configuration"](https://code.claude.com/docs/en/model-config) (consulted 23 December 2026).
- Anthropic, ["Context editing"](https://platform.claude.com/docs/en/build-with-claude/context-editing) and ["Compaction overview"](https://platform.claude.com/docs/en/build-with-claude/compaction), and OpenAI, ["Compaction"](https://developers.openai.com/api/docs/guides/compaction) (consulted 23 December 2026).
- Martin, L., ["Context Engineering for Agents"](https://rlancemartin.github.io/2025/06/23/context_engineering/) (June 2025).
- Jiang, H. *et al.*, ["LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models"](https://arxiv.org/abs/2310.05736) (EMNLP 2023).
- Pan, Z. *et al.*, ["LLMLingua-2: Data Distillation for Efficient and Faithful Task-Agnostic Prompt Compression"](https://arxiv.org/abs/2403.12968) (Findings of ACL 2024).
- Xu, F., Shi, W. and Choi, E., ["RECOMP: Improving Retrieval-Augmented LMs with Compression and Selective Augmentation"](https://arxiv.org/abs/2310.04408) (arXiv 2023).
- Bai, Y. *et al.*, ["LongBench: A Bilingual, Multitask Benchmark for Long Context Understanding"](https://arxiv.org/abs/2308.14508) (arXiv 2023, ACL 2024).
- Liu, N. F. *et al.*, ["Lost in the Middle: How Language Models Use Long Contexts"](https://arxiv.org/abs/2307.03172) (arXiv 2023, TACL 2024).

---

## What to read next

- **[Post 13 - Isolate strategies](ctx-013):** the operation to reach for when compression would lose what the task needs.
- **[Post 30 - Capstone: email reply agent](ctx-030):** the two-trigger policy and the structured summary prompt applied to long email threads.
