# 05 - The economics of context: pricing, caching, and latency

> **TL;DR.** An application built on a large language model (LLM) can work well in a notebook and still cost too much to ship, because production multiplies the cost of every call. In this post we price one call, look at why an answer costs more per token than a prompt, and find out when prompt caching saves money and when it adds to the bill. The same reasoning explains why a long prompt keeps your users waiting. The prices will age, so take the method with you and look the rates up again.

![Three horizontal bars price one agent call on Claude Sonnet 5.6, 10,500 input tokens and 400 output tokens. With no caching the call costs 0.02500 dollars; the first call, which writes the 4,600-token prefix of layers 01 and 02 to the cache, costs 0.02730; a later call that reads the prefix costs 0.01626. Only the prefix segment changes between the bars.](diagrams/01-cache-miss-and-hit.svg)

*The same call, priced three ways. The cache changes only what the first two layers cost, and that is enough to take 35% off every later call that reads it.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Volume decides the bill.** Our example call costs two and a half cents. At 200,000 calls a day, that is 5,000 dollars a day.
- **Long answers are expensive.** An output token costs five times an uncached input token at every rate we use, so 2,500 tokens of answer cost as much as 12,500 tokens of prompt.
- **Caching discounts only the part of the prompt that repeats.** On Claude Sonnet 5.6, a cache read takes 95% off a 4,600-token prefix, and 35% off the whole call.
- **Caching can also raise the bill.** Writing to the cache costs 1.25 times the normal price. If the prefix changes on every call, or the calls come too far apart, you pay that premium each time and never get the discount.
- **A cache hit shortens the wait as well.** The model skips the cached prefix, so the first word can come sooner. The rest of the answer takes as long as before.
- **A cheap model can turn expensive.** On Claude Haiku 5.5, every rate is five times as high once the prompt passes 100,000 tokens, and cached tokens count.

**Have ten minutes?** Read [Section 3](#3-input-against-output-prefill-and-decode) for the price of an answer, [Section 4](#4-prompt-caching-in-depth) for the rules of the cache, and [the case file](#case-file-the-lost-property-desk) for a bright idea that multiplies the bill.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 04 - Tokens, windows, and budgets](ctx-004).
>
> **Safe to skip?** You can skip this post if you can price a call at any tier with and without a cache hit, and say why a request id in the system prompt raises the bill.
>
> **After reading, you will be able to:**
>
> - Price a call at any tier from its input and output tokens, and predict how prompt caching changes the bill.
> - Explain why output tokens cost more than input tokens and why a long prompt delays the first token, in terms of prefill and decode.
> - Design a stable-prefix layout that maximises cache hits, and name the changes that silently invalidate it.
> - Decide whether caching a prefix pays for its write premium, from how often the prefix is reused within the cache lifetime.
> - Set cost guardrails before launch: per-call budgets, model routing, a capped output length and cache-hit monitoring.

---

## 1. The question: why can a working demo not ship?

You have built a customer-support agent. You send it twenty questions, it answers well, and the whole afternoon costs you less than three dollars. Then somebody asks what it will cost when real customers use it.

It is the agent we sized in [post 04](ctx-004). With illustrative token counts, each call sends about 10,500 input tokens and gets 400 output tokens back. We will use a mid-tier model that charges 2 dollars per million input tokens and 10 per million output tokens. The input costs $10{,}500 \times 2 / 10^6 = 0.021$ dollars and the output $400 \times 10 / 10^6 = 0.004$. Together that is 0.025 dollars, two and a half cents.

The agent goes live with 10,000 conversations a day. A conversation has four turns, and in each turn the agent calls the model five times (all illustrative). That makes $10{,}000 \times 4 \times 5 = 200{,}000$ calls and 5,000 dollars a day, before any infrastructure. The demo cost a few dollars, and only the multiplier changed. The gap between a demo and a product is often not quality. It is arithmetic.

> **Predict first.** A developer adds one small safety check: a sixth call of the same size, in every turn. How much does it add to the daily bill?
>
> - **A.** About 250 dollars
> - **B.** About 1,000 dollars
> - **C.** About 5,000 dollars

<details>
<summary>Check your prediction</summary>

**B.** There are $10{,}000 \times 4 = 40{,}000$ turns a day, so the check makes 40,000 more calls, and $40{,}000 \times 0.025 = 1{,}000$ dollars. Answer A counts conversations. Answer C is the price of all the other calls together. A check that costs two and a half cents adds about 30,000 dollars a month.

</details>

> **Watch out.** Price the deployment and not the demo. Conversations, turns and calls per turn multiply each other, and the last factor is easy to overlook, because the customer never sees those calls.

Three things about a call matter most, and you control all of them: which model it goes to, how its context is ordered so that part of it can be cached, and how long the answer runs.

---

## 2. Cost per million tokens

Providers quote one rate for **input**, the prompt that you send, and another for **output**, the tokens that the model generates, its thinking included. These are the rates of the three models that the series uses as running examples, from Anthropic's ["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing) page as consulted on 23 December 2026:

| Tier | Running model | Input, dollars per million tokens | Output, dollars per million tokens |
|---|---|---|---|
| Frontier | Claude Opus 5.6 | 4 | 20 |
| Mid | Claude Sonnet 5.6 | 2 | 10 |
| Cheap | Claude Haiku 5.5, prompts up to 100,000 tokens | 0.10 | 0.50 |

Read down the table, and the frontier tier costs forty times the cheap tier for the same token. That gap makes it worth sending easy work to a cheaper model (Section 7). Read across, and output costs five times input in every row.

> **Watch out.** Claude Haiku 5.5 has two price lists. Once a prompt passes 100,000 tokens, cached ones included, the whole request costs five times as much: 0.50 dollars for input and 2.50 for output. The gap to the frontier tier shrinks from forty times to eight. Our other two models charge one price at every length.

How long will this table hold? A generation ago, the same three tiers were Claude Opus 4.6 at 5 and 25 dollars, Claude Sonnet 4.5 at 3 and 15, and Claude Haiku 4.5 at 1 and 5. The gap between top and bottom was five times, and now it is forty. So look up the ratios again as well as the prices.

A lower price can also mislead. Models from Claude 4.7 on cut the same text into about 30% more tokens. So the fall from 5 dollars to 4 on Opus saves you nothing on the same text.

---

## 3. Input against output: prefill and decode

Why should a token cost five times as much on the way out as on the way in? Let's try the consequence first.

> **Predict first.** Two calls go to Claude Sonnet 5.6. One sends a short prompt of 2,000 tokens and gets a long answer of 2,500. The other sends 12,000 tokens and gets a short answer of 200. Which costs more?
>
> - **A.** The short prompt with the long answer
> - **B.** The long prompt with the short answer, by a little
> - **C.** The long prompt with the short answer, by almost three times, because it has almost three times as many tokens in all

<details>
<summary>Check your prediction</summary>

**A.** For the first call, the input costs $2{,}000 \times 2 / 10^6 = 0.004$ dollars and the output $2{,}500 \times 10 / 10^6 = 0.025$, together 0.029. For the second, it is $12{,}000 \times 2 / 10^6 = 0.024$ and $200 \times 10 / 10^6 = 0.002$, together 0.026. The first call sends a sixth of the input and is still dearer, because its 2,500 output tokens cost as much as 12,500 input tokens would.

</details>

![Two calls on Claude Sonnet 5.6 drawn in tokens and in dollars. The short prompt sends 2,000 input tokens and gets 2,500 output tokens, costing 0.00400 plus 0.02500, 0.02900 dollars. The long prompt sends 12,000 input tokens and gets 200, costing 0.02400 plus 0.00200, 0.02600 dollars.](diagrams/02-output-asymmetry.svg)

*Both calls, drawn twice. In tokens the long prompt is the big one. In dollars it is the long answer.*

The five-to-one ratio fits the way the two halves of a call run on the hardware, as Pope et al. (["Efficiently Scaling Transformer Inference"](https://arxiv.org/abs/2211.05102), 2022) describe them:

- **Prefill** reads the prompt. The model processes all input tokens together, in parallel. It stores the key and value tensors of every position in its key-value (KV) cache, which we met in [post 03](ctx-003).
- **Decode** writes the answer. Each output token needs its own forward pass through the model, and that pass depends on the token before it. So the tokens of one answer cannot be computed side by side as the input can.

Per token, decode therefore keeps the hardware far less busy than prefill does. Providers do not publish what a call costs them, so this explanation fits the price ratio and is not a statement from the price page.

The effect is largest where answers are long: a model that thinks aloud, an agent that narrates every step, a code assistant that writes a whole file again to change one line.

> **Tip.** Ask for short answers in the system prompt, and set `max_tokens`, the limit on output length, thinking included, to fit the task.

---

## 4. Prompt caching in depth

Your agent sends the same system prompt and the same tool list again and again, and each time the model works through them from the start. **Prompt caching** ends that. The provider stores the processed state of the beginning of a prompt, the **prefix**, which is in effect the KV cache of those positions. When a later request starts with the same prefix, that state is reused.

The rules are strict, and a miss raises no error. Those below are Anthropic's, from its ["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) documentation as consulted on 23 December 2026.

### What counts as a hit

**The prefix has to be identical.** You mark where a cacheable prefix ends with a **cache breakpoint**, a `cache_control` marker on a content block. A request can carry up to four. A hit needs "100 percent identical prompt segments", text and images included, up to and including the marked block.

If there is no stored entry at a breakpoint, the system walks back one block at a time and looks for an earlier one. It checks at most 20 positions, the breakpoint included. So a change inside a prefix makes that entry useless, and only an entry that ends before the change can still be read. Everything after the reused part is computed again, and billed as new input or as a cache write.

**The order is tools, then system, then messages.** A change at one level invalidates that level and all later ones. In the layer numbers of this series, the tool definitions (layer 02) come first and the system prompt (layer 01) second. Layers 03 to 06 follow in the messages.

So if you edit the system prompt, the cached tool list stays readable, provided that a breakpoint marks its end. If you change one tool definition, everything after it is lost. [Post 02](ctx-002) draws the same rule in layer order.

**Put what repeats first and what changes last.** Tool definitions, a frozen system prompt, long worked examples, and a large document with several questions about it all cache well. The user's message, the chunks retrieved for this turn, and the current time do not.

> **Watch out.** Put a request id near the front of the system prompt, and the prefix changes on every call. With one breakpoint after the system prompt, our agent then pays to write the cache each time and never reads it: 0.0273 dollars a call, against 0.0250 with no caching at all. A clock spoils the cache as often as it ticks, and a user's name splits it into one entry per user. Move such values into layer 03, 04 or 06.

Ji (["Context Engineering for AI Agents: Lessons from Building Manus"](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus), July 2025) gives the same warning about timestamps. The article also recommends an append-only context, where nothing earlier is rewritten, and deterministic serialisation, which means that the same data always turns into the same text.

> **Find the mistake.** An agent has the same eight tools on every call, and this code builds the list:
>
> ```python
> TOOLS = {"search_orders", "issue_refund", "track_parcel",
>          "find_customer", "open_ticket", "search_help",
>          "send_email", "book_callback"}
> tools = [SCHEMAS[name] for name in TOOLS]
> ```
>
> On a developer's machine, in one long-running process, the cache works perfectly. In production, every call starts a fresh process, and almost every call misses.

<details>
<summary>Show the mistake</summary>

**`TOOLS` is a set, and a set has no fixed order.** Python varies the hashing of strings from one process to the next, so two processes can list the same eight tools in different orders. When we tried it, 40 processes gave 40 different orders. The prompt means the same, but the text differs, and the tools stand at the very front of the prefix. Each order needs a cache entry of its own. Write `sorted(TOOLS)`, and fix the order of the keys in the JavaScript Object Notation (JSON) as well.

</details>

**Short prefixes are not cached.** The minimum depends on the model. It is 512 tokens for all three of our running models, and up to 4,096 for some others on the page.

> **Watch out.** Nothing tells you that a prefix is too short. If you mark a 400-token system prompt, with no tools before it, nothing is cached and no error is returned. The only sign is in the usage numbers of the response: zero tokens written to the cache, zero read.

### What a write and a read cost

An entry lives for five minutes by default, and each use refreshes it at no extra cost, so a prefix that is read every few seconds stays warm. For slower traffic there is a lifetime of one hour. Writing and reading have their own prices:

| Operation | Price, as a multiple of the base input price |
|---|---|
| Write, five-minute lifetime | 1.25 |
| Write, one-hour lifetime | 2 |
| Read, most models, Claude Haiku 5.5 included | 0.1 |
| Read, Claude Opus 5.5 and 5.6, Claude Sonnet 5.5 and 5.6 | 0.05 |
| Read, Claude Fable 5.1 and 5.2, Claude Mythos 5.1 and 5.2 | 0.025 |

According to the "Pricing" page, the five-minute cache saves money after one read, and the one-hour cache after two. Here are both, for the 4,600-token prefix of our agent:

![A line chart of the cumulative cost of a 4,600-token prefix over five calls on Claude Sonnet 5.6. Without caching it rises to 0.04600 dollars. A five-minute cache costs more on call 1 and less from call 2, ending at 0.01334. A one-hour cache costs more on calls 1 and 2 and less from call 3, ending at 0.02024. A cache that expires between calls ends highest, at 0.05750.](diagrams/03-write-premium-break-even.svg)

*Call 1 costs more with caching than without. After that, each read costs a twentieth of a full send. The dotted line is what happens when no read ever comes.*

### When caching costs more

The dotted line, "expires between calls", is the trap. Think of a batch job that calls the model every ten minutes with the default lifetime of five. Each call finds the entry gone and writes it again. None of them ever reads it, so the prefix costs 1.25 times as much as it would without caching. For that rhythm, the one-hour lifetime or no caching at all is cheaper.

### Other providers

The principle is the same elsewhere. Both pages were consulted on 23 December 2026:

- **OpenAI** enables caching by default on supported models, according to its ["Prompt caching"](https://developers.openai.com/api/docs/guides/prompt-caching) guide. Cached input is discounted by up to 95%, depending on the model. From GPT-5.6 on, a cache write costs 1.25 times the uncached rate there too, for the default lifetime of 30 minutes.
- **Google** enables implicit caching by default for Gemini 2.5 and newer models, according to its Gemini application programming interface (API) documentation (["Context caching"](https://aistudio.google.com/docs/caching)). Gemini 2.5 and 3 models also offer explicit caching, in which your application creates and manages the cache objects. Gemini 4 models do not, and from 12 January 2027 they will charge 1.25 times the input rate for a cache write.

With all three, the habit that pays is the same: **order the context from stable to volatile.**

---

## 5. The latency of a call

Meanwhile, your user looks at an empty screen. The two phases that explain the price also split the time of a call (Pope et al., 2022):

$T_{\text{total}} = T_{\text{prefill}} + N_{\text{out}} \cdot T_{\text{decode}}$

Here $N_{\text{out}}$ is the number of output tokens, and $T_{\text{decode}}$ is the time of one decode step. The network and any queue come on top. A turn with five calls goes through all of this five times.

**Prefill decides when the answer starts.** Every prompt token has to be processed before the first output token can appear. So a long context means a long **time to first token** (TTFT), the wait until the user sees something happen.

**Decode decides how long it goes on.** Each generated token adds one forward pass. For a given model and context length, the time per token is roughly constant.

Streaming shows the tokens as they arrive, so it hides decode well. It cannot hide prefill, because during prefill there is no token to show. That is why an agent with a long context feels slow to start even when it streams. If the model thinks before it answers, the user waits through that part of decode as well.

A cache hit takes the cached prefix out of prefill. On our agent's call, the model then computes 5,900 input tokens and not 10,500, while decode stays the same:

![Two rows show one agent call. On a cache miss, prefill computes 10,500 input tokens before the first token, then decode runs 400 passes, one per output token. On a cache hit, 4,600 prefix tokens are read from the cache, prefill computes 5,900 tokens, the first token comes sooner, and decode is the same 400 passes. Prefill boxes are to scale in tokens, not seconds.](diagrams/04-turn-latency.svg)

*A hit shortens the part of the call before anything can appear.*

> **Good to know.** How many seconds does a hit save? That depends on the provider, the model and the load, and we did not measure it. Anthropic gives no figure either, only that you "generally see improved time-to-first-token for long documents".

---

## 6. A worked example, with and without caching

Now we can price one call of our agent both ways, with the illustrative token counts of [post 04](ctx-004):

| Layer | Tokens | Changes between calls? |
|---|---|---|
| 01 System prompt | 3,000 | no |
| 02 Tools and MCP descriptions (eight tools) | 1,600 | no |
| 03 Memory and state | 1,200 | yes |
| 04 Retrieved chunks (top five) | 2,500 | yes |
| 05 Conversation history (compressed) | 2,000 | yes |
| 06 User instruction | 200 | yes |
| **Input total** | **10,500** | |
| Output (a short reply, thinking included) | 400 | |

Layer 02 holds the tool schemas, including those that come through the Model Context Protocol (MCP, [post 15](ctx-015)). Layer 04 is filled by retrieval-augmented generation (RAG, [post 11](ctx-011)).

Layers 01 and 02 are the cacheable prefix: 4,600 tokens, which clears the minimum of all three running models. We treat the other 5,900 tokens as new on every call, at the full input price. An agent that only appends to its context within a turn could cache more, with a second breakpoint further back.

The core of [`cost_model.py`](codebox) is one function. It splits a call into the prefix, the rest of the input and the output, and applies the cache multiplier to the prefix only:

```python
def call_cost(rate, prefix, rest, output, prefix_mode="none"):
    """Dollar cost of one call, split into its parts.

    rate: {"input": $/M, "output": $/M, "cache_read": fraction of the input price};
    prefix: tokens of the cacheable prefix; rest: input tokens after it;
    prefix_mode: "none" (no caching), "write" (a five-minute cache write) or
    "read" (a cache hit).
    """
    factor = {"none": 1.0, "write": CACHE_WRITE_5M, "read": rate["cache_read"]}[prefix_mode]
    parts = {
        "prefix": prefix * rate["input"] * factor / 1e6,
        "rest": rest * rate["input"] / 1e6,
        "output": output * rate["output"] / 1e6,
    }
    parts["total"] = sum(parts.values())
    return parts
```

On Claude Sonnet 5.6, in dollars:

| Call | Prefix | Layers 03 to 06 | Output | Total |
|---|---|---|---|---|
| No caching | 0.00920 | 0.01180 | 0.00400 | 0.02500 |
| First call, writes the prefix | 0.01150 | 0.01180 | 0.00400 | 0.02730 |
| Later call, reads the prefix | 0.00046 | 0.01180 | 0.00400 | 0.01626 |

In the last row, the prefix is read at 0.10 dollars per million: $4{,}600 \times 0.10 / 10^6 = 0.00046$. So a discount of 95% on the prefix becomes a discount of 35% on the call.

> **Predict first.** On Claude Sonnet 5.6, a cache read takes 35% off this call. We send the same tokens to all three running models. Where does caching take the smallest share off the call?
>
> - **A.** On Claude Opus 5.6, because its output costs the most
> - **B.** On Claude Haiku 5.5, because its cache read has the smaller discount
> - **C.** Nowhere, because output costs five times input on all three

<details>
<summary>Check your prediction</summary>

**B.** It is 33.1% on Claude Haiku 5.5, and 35% on the other two. Opus costs exactly twice as much as Sonnet for input, output and cached input alike, so the shares stay the same. Haiku reads its cache at 0.1 times the input price and not 0.05, so a little less comes off.

</details>

As a share of the call, that gap can never pass five points. On the prefix alone, though, a read at 0.1 costs twice as much as a read at 0.05.

<details>
<summary>Show the script's output</summary>

```text
input per call: 10500 tokens (prefix 01-02: 4600, layers 03-06: 5900); output: 400

cost of one call, dollars
model               no caching  cache write  cache read  saving
Claude Opus 5.6       0.050000     0.054600    0.032520   35.0%
Claude Sonnet 5.6     0.025000     0.027300    0.016260   35.0%
Claude Haiku 5.5      0.001250     0.001365    0.000836   33.1%

Sonnet 5.6, none : prefix 0.00920 + layers 03-06 0.01180 + output 0.00400 = 0.02500
Sonnet 5.6, write: prefix 0.01150 + layers 03-06 0.01180 + output 0.00400 = 0.02730
Sonnet 5.6, read : prefix 0.00046 + layers 03-06 0.01180 + output 0.00400 = 0.01626
cache-hit rate of a warm call: 4600 / 10500 = 43.8%

Sonnet 5.6, 200000 calls a day: no caching 5000.00, cached 3252.01, difference 1747.99

Sonnet 5.6, cumulative prefix cost over calls 1 to 5, dollars
  no caching 0.00920  0.01840  0.02760  0.03680  0.04600
  5-minute   0.01150  0.01196  0.01242  0.01288  0.01334
  1-hour     0.01840  0.01886  0.01932  0.01978  0.02024
  lapsed     0.01150  0.02300  0.03450  0.04600  0.05750

Sonnet 5.6, 2000 in + 2500 out: 0.00400 + 0.02500 = 0.02900
Sonnet 5.6, 12000 in + 200 out: 0.02400 + 0.00200 = 0.02600
```

</details>

### Back to the daily bill

At 200,000 calls a day, the uncached bill was 5,000 dollars. If traffic never pauses for five minutes, the prefix is written once and then stays warm all day. One write and 199,999 reads cost 3,252.01 dollars. That is 1,747.99 dollars less per day, or about 52,400 over a 30-day month, at our illustrative counts and volume.

How do you know that the cache works? Watch the **cache-hit rate**, the share of input tokens that are read from the cache.

> **Find the mistake.** A teammate reads the usage numbers of this agent and reports: "Only 43.8% of our input tokens come from the cache. More than half of them miss. The cache is broken, and we should aim for 90%."

<details>
<summary>Show the mistake</summary>

**For this layout, 43.8% is a perfect score.** The prefix is 4,600 of the 10,500 input tokens, and in this layout nothing after it is cached, so no call can read more than that. A target of 90% would need another layout, with far more of the input behind a breakpoint. Compare a hit rate with what the layout allows.

</details>

---

## 7. Cost guardrails to ship

Build these four guardrails before launch, and not after the first invoice.

**Give each workflow a budget, and enforce it in code.** Set a token ceiling for each layer, as [post 04](ctx-004) does, and a dollar ceiling for each call. Retrieval and history grow on their own when nobody is watching. A hard cap turns silent overspending into an error that somebody sees.

**Send easy work to a cheaper model.** Classification, intent detection, extraction and summaries of old history are short, well-defined steps. In Section 2's table, the cheap tier does them for a fortieth of the frontier price per token. Two patterns are common:

- In a **cascade**, the cheap model tries first, and a stronger one takes over only when a check flags the answer.
- In **plan and execute**, a frontier model writes the plan once, and cheaper models carry out the steps.

Both aim to cut the average cost of a task. Whether the quality holds is a question for an evaluation suite ([post 20](ctx-020)).

**Watch the cache-hit rate.** A cache that you cannot observe is a cache that you cannot trust. In the usage block of every response, Anthropic reports the tokens read from the cache (`cache_read_input_tokens`), the tokens written to it (`cache_creation_input_tokens`), and those after the last breakpoint (`input_tokens`). OpenAI reports `cached_tokens`. Put the rate beside latency and errors on your dashboard. Ji (2025) calls the KV-cache hit rate "the single most important metric" for an AI agent in production. [Post 22](ctx-022) builds the traces and dashboards for it, and the RAG chatbot of [post 28](ctx-028) applies all of this to a real system.

> **Watch out.** When the hit rate drops right after a release, suspect a changed prefix first. Somebody may have edited the system prompt or reordered the tools. Even a good edit makes you pay for a new write, so collect prompt changes into planned releases.

**Set `max_tokens` on purpose.** Output is the expensive side, so an answer without a limit is a bill without a limit. Choose a cap for each workflow, and leave room for thinking, which counts towards it. If answers keep hitting the cap, ask first whether the step does too much at once.

---

## Case file: the lost-property desk

A railway company has an assistant that answers questions such as "I left a green umbrella on the 8:15". The company and its token counts are invented.

The assistant runs on Claude Sonnet 5.6 and makes 40,000 calls a day, spread evenly around the clock. Each call sends a stable prefix of 3,500 tokens and 1,500 tokens that change, and gets an answer of 1,000 tokens, because the model likes to recite the claims policy. Caching is off. A call costs 0.0200 dollars, and the day costs 800. You have been asked to bring that down.

> **Case question 1.** You can make one change this week. Which saves the most per call?
>
> - **A.** Turn on caching for the prefix.
> - **B.** Halve the 1,500 tokens that change.
> - **C.** Get the answers down from 1,000 tokens to 300.

<details>
<summary>Check your answer</summary>

**C.** Shorter answers save $700 \times 10 / 10^6 = 0.0070$ dollars per call. Caching saves 95% of the prefix price, $3{,}500 \times 1.90 / 10^6 = 0.00665$, once the prefix is warm. Halving the changing input saves $750 \times 2 / 10^6 = 0.0015$. Caching is a close second, and nothing stops you from doing it next week.

</details>

You make both changes, and the day costs about 254 dollars. Then an evaluation shows that Claude Haiku 5.5 answers these questions just as well. You switch, and the day costs about 13 dollars.

Now a colleague has an idea. At one cent per million tokens, a cache read on this model is almost free. So why not put the whole claims manual, 110,000 tokens, into the stable prefix? The estimate says 57 dollars a day.

> **Case question 2.** The manual goes in, it caches, and nothing else changes. What does the day cost?
>
> - **A.** About 57 dollars, as estimated
> - **B.** About 287 dollars, more than on Claude Sonnet 5.6 without the manual
> - **C.** About 2,330 dollars, because a prefix that long is billed at the full input price

<details>
<summary>Check your answer</summary>

**B.** The prompt now has 115,000 tokens. That is over 100,000, and cached tokens count, so every rate is five times as high. The prefix costs $113{,}500 \times 0.05 / 10^6 = 0.005675$ dollars. The changing input and the answer add 0.00075 each. That is 0.007175 dollars a call, or 287 a day, five times the estimate. The cache works. The colleague used the price of a short prompt.

</details>

> **Case question 3.** Somebody finds 20,000 tokens of appendices in the manual that no traveller ever asks about. What happens to the bill if you take them out?
>
> - **A.** It falls to about 49 dollars a day.
> - **B.** It falls by about a sixth, in line with the tokens.
> - **C.** It hardly moves, because cached tokens cost next to nothing.

<details>
<summary>Check your answer</summary>

**A.** The prompt shrinks to 95,000 tokens and drops under the threshold, so every rate falls to a fifth. The prefix costs $93{,}500 \times 0.01 / 10^6 = 0.000935$ dollars, and the rest adds 0.0003. That is 0.001235 dollars a call. About a sixth fewer tokens, and 83% off the bill.

</details>

<details>
<summary>Close the case</summary>

Shorten the answers, turn on caching, and move to the smaller model, since the evaluation supports it. Add the manual only if it makes the answers better: even the short version almost quadruples the bill, and every token competes for the model's attention. If you do add it, put a hard limit on the prompt, well below 100,000 tokens, so that a longer question or a new chapter cannot push you over the edge unnoticed.

</details>

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Pricing the demo and forgetting how many calls the deployment makes.
2. Trimming the prompt while the answers, at five times the price per token, run on.
3. Assuming that caching always saves money, although a prefix that is never read costs 1.25 or 2 times as much.
4. Letting something that changes, such as a request id or an unstable tool order, slip into the prefix.
5. Carrying one price over to another model, or to a longer prompt on the same model.
6. Trusting last quarter's price table.

---

## Further reading

- Anthropic, *["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing)* (consulted 23 December 2026): the rates in Section 2, and the prices of cache writes and reads.
- Anthropic, *["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)* documentation (consulted 23 December 2026): all the rules of Section 4, the multipliers with their exceptions, and the usage fields.
- Pope, R. *et al.*, *["Efficiently Scaling Transformer Inference"](https://arxiv.org/abs/2211.05102)* (2022): prefill and decode, for Sections 3 and 5.
- Ji, Y. (Manus), *["Context Engineering for AI Agents: Lessons from Building Manus"](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)* (July 2025): the hit rate as the number to watch, and the case against timestamps in the prefix.
- OpenAI, *["Prompt caching"](https://developers.openai.com/api/docs/guides/prompt-caching)* guide, and Google, *["Context caching"](https://aistudio.google.com/docs/caching)* (Gemini API documentation), both consulted 23 December 2026: how the other two providers in Section 4 do it.

---

## What to read next

- **[Post 06 - Five context failure modes](ctx-006):** what goes wrong in the answers when a context is laid out or budgeted badly, and the first fix for each failure.
- **[Post 22 - Observability, tracing, and cost](ctx-022):** measures the cost per call and the cache-hit rate, so that the guardrails of Section 7 have data to work with.
