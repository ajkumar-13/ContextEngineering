# 18 - Context for reasoning models

> **TL;DR.** A reasoning model works on a problem before it writes the first word of its answer, and that work is made of tokens too. We give it a line in the budget, set it with an effort level, and follow what it leaves behind in the history and the cache. One question runs through the post: when does more thinking help, and when do you only pay for it?

![Three dashed bars for one hard turn on Claude Opus 5.6 at low, medium and high effort: the same 10,500 input tokens by layer, then 1,000, 4,000 or 16,000 thinking tokens and a 1,500-token answer, costing 0.07452, 0.13452 and 0.37452 dollars.](diagrams/01-thinking-in-the-budget.svg)

*One turn at three effort levels. The prompt and the answer stay the same, and only the thinking in between grows.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **A large window holds text. It does not combine facts.** Combining them takes computation, and a reasoning model does it in thinking tokens before its answer.
- **Thinking is output.** It costs five times as much per token as fresh input, and it counts towards `max_tokens`. A cap sized for the answer alone can return no answer at all.
- **Effort is a dial and not a quota.** The same level can bring no thinking on an easy question and thousands of tokens on a hard one. Set it per workflow, because a top-level change can make a cached conversation miss.
- **Old thinking stays in the history,** at its full length, even when the text of its blocks is empty.
- **Pass thinking blocks back unchanged, and copy their text nowhere.** In the system prompt it breaks the cache, and Claude Opus 5.6 can refuse the request. In a memory store, a rejected idea comes back as a fact.
- **A tool loop is one turn with many requests.** Each may think, and each has its own `max_tokens`.
- **More thinking does not supply a missing fact.** Retrieval or a tool does.

**Have ten minutes?** Read [Section 4](#4-thinking-tokens-against-the-six-layer-budget) for the budget, [Section 5](#5-keep-the-traces-text-out-of-the-applications-layers) for the trace, and [the case file](#case-file-the-last-round) for three decisions.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 04 - Tokens, windows, and budgets](ctx-004).
>
> **Safe to skip?** Yes, if every token budget of yours already has a thinking line, and you know what a changed effort level or a copied trace does to the cache.
>
> **After reading, you will be able to:**
>
> - Budget thinking tokens as a separate output line, priced at the output rate, and size the output cap and the window to hold them.
> - Choose an effort level per task instead of one global setting, knowing that changing it inside a cached conversation can make the cached messages miss.
> - Keep the text of reasoning traces out of the application's own layers, the cached prefix and long-term memory, while passing thinking blocks back unchanged.
> - Budget an interleaved tool-use loop as up to one thinking segment per request, and keep its trail of tool calls and results at full fidelity.
> - Decide when thinking can replace a hand-built reasoning step and when low effort, retrieval or a tool call is the better choice.

---

## 1. The question: is a million-token reader a million-token reasoner?

It is the last evening of a chess club's tournament. Sixty players have finished four rounds, and the fifth is about to start. The club's assistant, on Claude Opus 5.6, has every result, the pairings and the tie-break rules in its prompt, 9,000 tokens in all. A player leans over the desk: "If I win tonight, can I still come third?"

The player gets an empty reply. There is no error message, and the usage report counts 1,000 output tokens. Somebody had set the output cap, `max_tokens`, to 1,000, because answers here fill only a few lines.

> **Predict first.** Which change is most likely to bring an answer?
>
> - **A.** Send fewer results, so that the prompt fits comfortably
> - **B.** Send the same request again
> - **C.** Raise the output cap, although the answer is one sentence long

<details>
<summary>Check your prediction</summary>

**C.** Before it answers, the model works through the possible results of the last round. That work comes before the first word and counts as output. It spent all 1,000 tokens, and the answer never began: the response holds a thinking block and no text. The prompt was not the problem: 9,000 tokens fill less than one percent of this model's window. A second try meets the same cap.

</details>

Claude Opus 5.6, the frontier model of this series, has a context window of 1,000,000 tokens (Anthropic, ["Context windows"](https://platform.claude.com/docs/en/build-with-claude/context-windows)). That number says how much one call may hold, not what the model can derive from it.

Older measurements agree. Liu et al. (["Lost in the Middle"](https://arxiv.org/abs/2307.03172), 2023) saw accuracy fall when the relevant document stood in the middle of inputs of about 3,000 tokens. RULER ([Hsieh et al., 2024](https://arxiv.org/abs/2404.06654)) added tracing, aggregation and question answering to the plain needle test. Almost all its models had nearly perfect needle scores, and still dropped sharply as the context grew ([post 03](ctx-003)). In its main table, 16 of the 17 long-context models reach the threshold only at a length shorter than the window they claim ([post 06](ctx-006)).

Holding text is a question of storage. Combining it is a question of computation, and computation has a unit. Each output token is one forward pass through the model ([post 05](ctx-005)). So, on one common account, a model that answers at once has only those passes in which to work.

Wei et al. (["Chain-of-Thought Prompting Elicits Reasoning in Large Language Models"](https://arxiv.org/abs/2201.11903), 2022) put a few worked examples into the prompt, with the intermediate steps spelled out. Large models then did better at arithmetic, commonsense and symbolic reasoning. A reasoning model is trained to write such steps itself.

[Post 25](ctx-025) makes the storage case against loading everything, and this post the computation case.

---

## 2. What a reasoning model does

A **reasoning model** generates intermediate tokens, its **thinking tokens**, before the visible answer and sometimes between its parts. DeepSeek-AI's R1 report ([2025](https://arxiv.org/abs/2501.12948)) describes openly how one is trained. Its first model, R1-Zero, learned by large-scale reinforcement learning, with no supervised fine-tuning before it. Behaviours such as self-reflection and verification emerged during that training.

We use the field names of Anthropic's application programming interface (API), from its ["Thinking"](https://platform.claude.com/docs/en/build-with-claude/thinking) pages (all consulted on 23 December 2026). Thinking arrives in `thinking` content blocks, ahead of the answer's `text` blocks. Three of their properties matter.

**You never get the raw reasoning.** A block has a `thinking` field, which holds a summary written by a different model, or nothing. On our three models it is empty by default. A request with `display: "summarized"` asks for the summary. Either way the block carries a `signature`, an encrypted copy of the full thinking. Only the API can read it, when the block comes back.

**You pay for all of it.** Thinking is billed as output, whatever is shown, and it counts towards `max_tokens`. The response reports it in `usage.output_tokens_details.thinking_tokens`, which is part of `output_tokens`.

**Earlier thinking can stay in the window.** When you pass earlier turns back, a **keep-all model** keeps the thinking of all of them in context and bills it as input. Claude Opus 4.5 and later, Sonnet 4.6 and later, and Haiku 5.5 do this. Claude Haiku 4.5 and older models keep only the turn in progress. On a keep-all model, old thinking becomes part of layer 05, conversation history.

> **Watch out.** Code that saves a reply and skips blocks that "look empty" throws the reasoning away, because it sits in the signature. Code that keeps only the type `thinking` loses the `redacted_thinking` blocks. Save the whole `content` list of each response, in order.

---

## 3. Adaptive thinking and the effort dial

The API first asked for a fixed budget: `thinking: {"type": "enabled", "budget_tokens": N}`, with N at least 1,024 and below `max_tokens`. That was a target and not a cap. The Claude 4.6 models still accept it, as deprecated. From Claude 4.7 on, it returns a 400 error.

Its replacement is **adaptive thinking**. For each request, the model decides whether to think, and for how long. On Claude Opus 5.6 and Sonnet 5.6, adaptive thinking is always on, and a request that tries to disable it fails. Claude Haiku 5.5 has it on by default and can be told not to think. You steer it with **effort**, which sits outside the `thinking` object:

```json
{
  "model": "claude-opus-5-6",
  "max_tokens": 32000,
  "thinking": {"type": "adaptive", "display": "summarized"},
  "output_config": {"effort": "high"},
  "messages": [{"role": "user", "content": "If I win tonight, can I still come third?"}]
}
```

There are five levels: `low`, `medium`, `high`, `xhigh` and `max` (["Effort"](https://platform.claude.com/docs/en/build-with-claude/effort)). Our three models accept all five, and `medium` is the default.

> **Predict first.** The desk now sends every question at `high`. Somebody asks: "When does round five start?" The time stands in the prompt. How much thinking do you expect?
>
> - **A.** About as much as for the question about third place, because the level is the same
> - **B.** Very little, perhaps none
> - **C.** None, because the API refuses `high` for a simple question

<details>
<summary>Check your prediction</summary>

**B.** The level is the same, and the question is not. Adaptive thinking looks at each request, and there is nothing to work out here. Anthropic gives an example at the default effort: a question about a capital city took 0 to 6 thinking tokens, and a pricing problem with two options 90 to 163. So your code has to handle replies with a thinking block and replies without one.

</details>

At `low`, the model thinks as little as possible. At `max`, only `max_tokens` limits the length. The level is a tendency: "a behavioral signal, not a strict token budget", says the "Effort" page. It shapes every output token, so lower effort also means fewer and terser tool calls.

### One level per conversation

Effort per task sounds like a new level for each message, but the cache objects. If the top-level effort changes between two requests on our models, the tools and the system prompt stay cached, and the cached messages can miss (["Thinking context and caching"](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/context-and-caching)). On Claude Opus 5 and earlier, even the first two can miss. Anthropic advises planning, on any model, as if the whole cache were lost.

[`thinking_budget.py`](codebox) prices this for 40,000 cached tokens of history. With the level unchanged, the cached input of the next call costs 0.00892 dollars. If the history misses, it is written again, for 0.20092. A router that flips between `low` and `high` can pay that at each flip.

So give each workflow or conversation one level. For one hard step, make a separate call at a higher level, and bring back its result.

> **Tip.** You can also change the effort for a single message. This beta feature adds a system message to the list, leaves the top-level setting alone, and keeps the cache.

---

## 4. Thinking tokens against the six-layer budget

Thinking spends from both accounts of [post 04](ctx-004).

**The window.** The output reserve, set through `max_tokens`, now has to hold the thinking and the answer. Claude Opus 5.6 allows up to 128,000 tokens.

**The bill.** Claude Opus 5.6 costs 4 dollars per million input tokens and 20 per million output tokens. A cache read costs 0.20 (["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing)). One thinking token costs as much as five fresh input tokens.

Take one hard turn of post 04's agent, with 10,500 input tokens. Its prefix of 4,600 tokens, layers 01 and 02, is read from the cache.

> **Predict first.** How many thinking tokens cost as much as this whole input?
>
> - **A.** About 1,200
> - **B.** About 2,100
> - **C.** About 10,500

<details>
<summary>Check your prediction</summary>

**A.** The prefix costs $4{,}600 \times 0.20 / 10^6 = 0.00092$ dollars, and the other 5,900 tokens cost 0.0236. Together that is 0.02452, and 1,226 thinking tokens cost the same. Answer B divides by five and forgets the cache. The better you cache, the more thinking dominates the bill.

</details>

[`thinking_budget.py`](codebox) adds an answer of 1,500 tokens and thinking at three levels. The counts are illustrative: no level has a fixed count, and Anthropic publishes none.

```text
effort  thinking  answer  output  thinking share  input $  output $  total $
low         1000    1500    2500          40.0%  0.02452   0.05000  0.07452
medium      4000    1500    5500          72.7%  0.02452   0.11000  0.13452
high       16000    1500   17500          91.4%  0.02452   0.35000  0.37452
```

At medium effort, $4{,}000 \times 20 / 10^6 = 0.08$ dollars of thinking already costs more than three times the input. At high effort, the thinking has more tokens than the prompt, makes up 91.4% of the output, and takes the turn to 5.03 times its low-effort cost.

> **Watch out.** Keep an old cap of 1,000 or 2,000 tokens, and hard questions come back cut off or empty, while easy ones pass every test. Check `stop_reason` before you use the text. If it is `max_tokens`, raise the cap or lower the effort.

### The second time you meet it

> **Find the mistake.** An agent keeps its whole conversation, with each turn at high effort as in the table. A developer estimates the input of turn five by adding up the text of all blocks: 16,500 tokens. "The thinking blocks are empty," the developer says, "so they add nothing."

<details>
<summary>Show the mistake</summary>

**The text is empty, and the thinking is still there.** The API restores it from the signature, and it counts at its full length. Four earlier turns bring four times 16,000 tokens, so turn five sends 80,500. A counter that reads only text will be wrong by 64,000 tokens here, and by more on each turn. Take the size from the `usage` block. (We assume that memory and chunks stay the same in all five turns. Section 5 shows why that matters.)

</details>

So thinking enters the budget twice: once as output, on the turn that generates it, and then as a growing part of layer 05. In the script, the old thinking of turn five costs 0.25600 dollars at the full input price and 0.01280 from the cache. The space in the window has no discount.

Two rules follow:

- **Choose effort per task.** High effort on every call is like loading every document into every prompt: you pay on turns that needed none. Greetings, lookups and format conversions belong at low effort.
- **Give thinking a line in the budget,** inside the output reserve, for each effort level that you use.

> **Tip.** Size that line from measured `thinking_tokens`, and look at the longest requests and not at the average. They are the ones that hit the cap.

<details>
<summary>Show the rest of the script's output</summary>

```text
high against low effort: 5.03 times the cost of the turn
high effort, thinking against the whole input: 16000 against 10500 tokens

cached input of a conversation with 40000 tokens of history
  effort level unchanged, all of it read:            0.00892
  level changed, history written again:              0.20092

input tokens of turn 5 at high effort, earlier turns kept in the history
  thinking blocks kept: 80500; left out: 16500; difference 64000
  the old thinking costs 0.25600 at the full input price, 0.01280 read from the cache
```

</details>

---

## 5. Keep the trace's text out of the application's layers

Two things go by the name of reasoning trace. The **thinking blocks** belong to the provider's protocol. Within a tool-use turn, you must send them back complete and unmodified. In later turns that is recommended, and you may leave out the oldest, the newest or all of them, but none in between. Edit a block, and the API answers with a 400 error.

The **text** of the trace is the summary in the `thinking` field, if you asked for one. Your application can copy it into the layers that it writes itself. We rule that copy out. A trace is a working note, full of ideas tried and dropped, and its job ends with this turn's answer.

### Not into the stable prefix

After each turn, an application adds the summary to the end of its system prompt. The conversation continues on Claude Opus 5.6, and the old thinking blocks go back unchanged. The signature ties a block to everything that stood before it: tools, system prompt and earlier messages.

> **Predict first.** What happens to the next request?
>
> - **A.** The model answers, and the system prompt is written to the cache again.
> - **B.** The model answers, without its earlier thinking.
> - **C.** The API refuses the request.

<details>
<summary>Check your prediction</summary>

**C.** The blocks were produced after another system prompt. Claude Opus 5.6 and Sonnet 5.6 check this and return a 400 error: the block is "bound to a different conversation". Claude Haiku 5.5 may refuse too. A is what you get if you send no earlier thinking blocks. B exists as a beta setting that drops the blocks that no longer match. New memory or new chunks in front of the history have the same effect as a new system prompt. Send them behind it, and leave the old ones where they were.

</details>

Without earlier thinking blocks, the request goes through, and you pay. Anthropic builds the prompt in the order tools, system, messages, and a cache hit needs an identical prompt up to a breakpoint (["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching); [post 05](ctx-005)). [`trace_cache.py`](codebox) copies 2,000 tokens of thinking text (an illustrative size) into one layer at a time, with breakpoints after the tools and after the system prompt:

![Four bars price the next call's input on Claude Opus 5.6 when 2,000 tokens of thinking text are copied: nowhere, 0.02452 dollars; into layer 06 or layer 03, 0.03252; into layer 01, 0.04892, with only 1,600 tokens read from the cache and 5,000 written again.](diagrams/02-where-the-trace-lands.svg)

*Every copy costs tokens. The copy in the system prompt also turns a cache read into a cache write.*

In layer 01, the trace leaves only the 1,600 tool tokens readable, and the 5,000 tokens of the new system prompt are written again. The input costs 0.04892 dollars and not 0.02452, on every turn, because the trace is always new.

<details>
<summary>Show the script's output</summary>

```text
next call's input, Claude Opus 5.6, 2000 tokens of turn 1 thinking text, illustrative sizes
where the thinking text goes         read 0.05x  written 1.25x  full price  input $
copied nowhere                             4600              0        5900  0.02452
appended to layer 06                       4600              0        7900  0.03252
saved to memory, back in layer 03          4600              0        7900  0.03252
spliced into layer 01                      1600           5000        5900  0.04892
```

On a live call, `cache_read_input_tokens` and `cache_creation_input_tokens` in the `usage` block show the same damage.

</details>

### Not into the other layers of the next turn

Behind the question, in layer 06, the text leaves the cache alone and adds 2,000 tokens at full price. The damage to quality is worse: a trace carries the rejected branches beside the accepted one, and out of context a rejected branch reads like a conclusion. Then two statements disagree, the conflict of [post 06](ctx-006). Carry only the answer forward, with any decision or fact that it produced.

### Not into long-term memory

Saved to the memory store and read back into layer 03, the trace costs the same as in layer 06, and it keeps costing in later sessions. It is the wrong content, the second class of bug of [post 08](ctx-008): something transient, read back as if it were still true. [Post 16](ctx-016) sorts what deserves to outlive a session into three kinds, episodic, semantic and procedural, and a deliberation is none of them. Write down the outcome: the decision, the preference, the corrected rule.

> **Good to know.** You may want traces for debugging. They belong in the trace store of [post 22](ctx-022), outside the window, beside the request that produced them. People read them there, and they never go back to the model.

### When the blocks themselves pile up

Clearing old thinking blocks is the compress operation of [post 12](ctx-012). Anthropic's ["Context editing"](https://platform.claude.com/docs/en/build-with-claude/context-editing) offers it on the server, in beta: the strategy `clear_thinking_20251015`, under the header `context-management-2025-06-27`, keeps the thinking of the last N assistant turns and clears the rest. The price: the cache is invalid from the point of clearing.

---

## 6. Interleaved thinking and tool calls

A player claims a draw. The assistant fetches the moves, thinks, looks up the rule, thinks again, and answers. Such reasoning between tool calls is **interleaved thinking**, and it comes with adaptive thinking. Only some older models, such as Claude Haiku 4.5 with a fixed budget, need a beta header for it, `interleaved-thinking-2025-05-14`.

To the API, a tool-use loop is one assistant turn, however many requests it takes. Each reply can bring a thinking block and a tool call. The application sends the result, and the next request repeats everything before it, with the thinking blocks unchanged.

> **Predict first.** The draw takes three requests, each with `max_tokens` at 8,000. How many output tokens can the turn cost at most?
>
> - **A.** 24,000
> - **B.** 8,000
> - **C.** 8,000, plus the thinking between the tool calls

<details>
<summary>Check your prediction</summary>

**A.** Each request has a limit of its own, and thinking counts within it. So the cap bounds a request and not the turn, and every further request adds another 8,000. A limit for the turn needs a cap on the number of requests, in your own code.

</details>

The second part of [`trace_cache.py`](codebox) follows a turn with three requests, with a cache breakpoint on the last block of each:

![One tool-use turn on Claude Opus 5.6, illustrative counts: thinking 1,200, tool call, result 800, thinking 900, tool call, result 600, thinking 700, answer. Three requests of 10,500, 12,600 and 14,200 input tokens read 4,600, 10,500 and 12,600 of them from the cache.](diagrams/03-interleaved-tool-turn.svg)

*In this example every reply thinks. Each request repeats the one before it, thinking blocks included, and reads it from the cache.*

**Budget up to one thinking segment per request.** Here 2,800 of the 3,400 output tokens are thinking, in three segments. A real loop can have fewer: a request that only processes a tool result may skip thinking at any level, and most of the reasoning typically falls on the first request. [Post 04](ctx-004)'s budget for a turn multiplies the thinking per request by the expected number of requests.

**Blocks that go back unchanged keep the loop cheap.** The turn's 37,300 input tokens cost 0.05354 dollars with the cache and 0.14920 without. A thinking block cannot carry `cache_control` itself. It is cached with the content around it, and counts as input when it is read.

<details>
<summary>Show the script's output</summary>

```text
one tool-use turn, three requests, thinking blocks passed back unchanged
request  input tokens  read from cache    new
      1         10500             4600   5900
      2         12600            10500   2100
      3         14200            12600   1600
input over the turn: 37300 tokens; cached 0.05354, uncached 0.14920
output over the turn: 3400 tokens, of which thinking 2800 in 3 segments (82.4%); 0.06800
```

</details>

> **Tip.** Long thinking and slow tools can outlast the default five-minute cache. If yours do, price the one-hour lifetime against writing the prefix again ([post 05](ctx-005)).

While the task runs, keep the trail of tool calls and results at full fidelity, because it records what the agent did and saw. The thinking between them is working memory: later you may clear it, at the cache price of Section 5.

---

## 7. When reasoning replaces scaffolding, and when not to reach for it

**Where it replaces scaffolding.** A reasoning model can absorb steps that older pipelines ran as separate prompts: splitting a question into sub-queries ([post 09](ctx-009)), planning over several hops, self-critique, a second look at the arithmetic. Anthropic's ["Building effective agents"](https://www.anthropic.com/engineering/building-effective-agents) (December 2024) recommends "finding the simplest solution possible, and only increasing complexity when needed". But logic then moves from code that you can test into a trace that you cannot fully see. Steps that need determinism, tool access or an audit trail stay hand-built.

**Where not to reach for it:**

- **Simple, deterministic tasks.** A format conversion, a lookup, a classification into known classes. There is nothing to derive. Take low effort, or Claude Haiku 5.5 with thinking disabled, or plain code.
- **Paths where a user waits.** Thinking comes before the first word, so the user pays for it in time. Keep higher effort for work in the background.
- **Missing information.** More thinking will not supply a fact that the model does not have. That is a job for select: retrieval-augmented generation (RAG, [post 11](ctx-011)) or a tool call.

> **Watch out.** With `display: "omitted"`, the default on our models, a streamed answer starts sooner, because no summary is sent first. The thinking still takes its time, and the bill is the same. Only less thinking saves both.

A system that thinks hard on every turn is not a smart system. It is an untuned one.

---

## 8. Make it run

Both scripts, [`thinking_budget.py`](codebox) and [`trace_cache.py`](codebox), need only Python's standard library and call no model. For your own system, measure `thinking_tokens`, the time to the answer, and correctness, on the same hard tasks at each effort level. If a higher level gets no more answers right, you do not need it.

---

## Case file: the last round

Back to the chess club, which is invented. You are asked to approve its assistant, still on Claude Opus 5.6, for the regional championship. Three moments worry the club.

In round four it paired a player who had gone home at noon. The withdrawal was on a slip of paper at the desk. The rules for pairings are fixed: the same results must always give the same pairs, and any player may ask why.

> **Case question 1.** What do you approve for the pairings?
>
> - **A.** High effort, with a request to check each pairing twice
> - **B.** The same setup, with the slips typed into the prompt before each round
> - **C.** A pairing program that reads the list of withdrawals, while the assistant answers questions about its result

<details>
<summary>Check your answer</summary>

**C.** The assistant could think for an hour and not learn of a slip of paper, so A buys nothing. B supplies the missing fact, and it would have prevented this mistake. But it leaves a job with fixed rules to a trace that nobody can replay or test. A program gives the same pairs every time and can show why. Somebody still has to enter the slip, as in B.

</details>

The assistant holds one long conversation per day, with cached history and effort at `low`. Most questions are lookups. About ten times a day a dispute comes up, and there it should think harder.

> **Case question 2.** Three volunteers have built three versions. Which do you try first?
>
> - **A.** For a dispute, the code ends the user's message with "Please think hard before responding."
> - **B.** For a dispute, the code adds "Think hard about this one" to the system prompt, and removes it afterwards.
> - **C.** For a dispute, the code sets the top-level effort to `high`, and back to `low` afterwards.

<details>
<summary>Check your answer</summary>

**A.** The new words stand at the end, behind everything that is cached, and they stay in the history like any other message. B changes the system prompt twice per dispute: everything from there on leaves the cache, and with earlier thinking blocks in the history, the request fails. C works, and each dispute can cost two writes of the whole history. Anthropic's documentation suggests this very sentence. If it does not bring enough thinking, change the effort for that message (the beta feature of Section 3), or run disputes as separate calls at `high`.

</details>

One ruling is appealed. The player asks for the reasons, and a volunteer finds the thinking summary of that call. It says that Black should perhaps lose two minutes, then that this is not so, and then it discusses White.

> **Case question 3.** What does the player get?
>
> - **A.** The summary, because it shows how the assistant really reasoned
> - **B.** A ruling with the facts, the rule and the conclusion, which the arbiter has checked
> - **C.** Nothing until the raw reasoning has been decoded from the signature

<details>
<summary>Check your answer</summary>

**B.** The summary was written by another model and still carries a penalty that was considered and dropped. Shown to Black, it starts a second dispute. The signature cannot be decoded by the club. Reasons that somebody will rely on belong in the answer itself: ask for the facts, the rule and the conclusion, and let a person sign them.

</details>

<details>
<summary>Close the case</summary>

Approve the assistant for questions and for draft rulings, and leave the pairings to a program. Keep one effort level per conversation, and ask for more thought at the end of the message. Set `max_tokens` for the thinking and the answer together, and let the code notice when a reply was cut off. File the rulings, and not the deliberations. Then the player at the desk gets an answer. (Third place is still possible, if board two ends in a draw.)

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Sizing `max_tokens` for the answer and forgetting the thinking before it.
2. Counting empty thinking blocks as nothing.
3. Changing the top-level effort from message to message in a cached conversation.
4. Copying the text of a trace into the system prompt, the next question or the memory store.
5. Dropping or editing thinking blocks before they go back.
6. Taking a summary, written by another model, for the reasoning itself, or letting code parse it.
7. Turning up the effort when a fact is missing.

---

## Further reading

- Anthropic documentation, consulted 23 December 2026: ["Thinking"](https://platform.claude.com/docs/en/build-with-claude/thinking), ["Adaptive thinking"](https://platform.claude.com/docs/en/build-with-claude/thinking/adaptive), ["Extended thinking"](https://platform.claude.com/docs/en/build-with-claude/extended-thinking), ["Effort"](https://platform.claude.com/docs/en/build-with-claude/effort), ["Thinking context and caching"](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/context-and-caching), ["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching), ["Context editing"](https://platform.claude.com/docs/en/build-with-claude/context-editing).
- Anthropic, ["Change tools or instructions without failing the prefix check"](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/change-tools-or-instructions) (consulted 23 December 2026): how to add to a conversation without losing its thinking.
- Anthropic Engineering, ["Building effective agents"](https://www.anthropic.com/engineering/building-effective-agents) (December 2024).
- Wei, J. *et al.*, ["Chain-of-Thought Prompting Elicits Reasoning in Large Language Models"](https://arxiv.org/abs/2201.11903) (2022).
- DeepSeek-AI, ["DeepSeek-R1: Incentivizing Reasoning Capability in LLMs via Reinforcement Learning"](https://arxiv.org/abs/2501.12948) (2025).
- Hsieh, C.-P. *et al.*, ["RULER"](https://arxiv.org/abs/2404.06654) (2024), and Liu, N. F. *et al.*, ["Lost in the Middle"](https://arxiv.org/abs/2307.03172) (2023): the evidence of Section 1.

---

## What to read next

- **[Post 19 - Multimodal context: images, PDF pages, and audio](ctx-019):** images and audio spend the same window and budget that thinking does.
- **[Post 17 - Advanced retrieval](ctx-017):** techniques for the case where the answer lacks information and not reasoning.
