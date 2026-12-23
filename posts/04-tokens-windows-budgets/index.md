# 04 - Tokens, windows, and budgets

> **TL;DR.** The newest large language models (LLMs) accept a million tokens in one call, so it is tempting to stop counting. In this post we count anyway: how many tokens a text really takes, how much of the window a call should use, and what that costs in money and time. We size a customer-support agent on the back of an envelope, before a line of it is written, and look at where such estimates break.

![A long bar for the 1,000,000-token context window of Claude Sonnet 5.6 with a very thin slice at its left end, zoomed into a strip of one call: 01 System prompt 3,000, 02 Tools and MCP descriptions 1,600, 03 Memory and state 1,200, 04 Retrieved chunks 2,500, 05 Conversation history 2,000, 06 User instruction 200, then 400 output tokens, 10,900 in all, with layers 01 and 02 bracketed as the 4,600-token stable prefix.](diagrams/01-window-and-budget.svg)

*The window is what a call may hold. The budget is what we choose to spend, and here it is about one percent of the window, divided among the six layers of [post 02](ctx-002).*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Words are a poor measure.** With OpenAI's encodings, a support ticket took 87 tokens as prose and 183 as indented JSON. On the current Claude tokeniser, English prose gives about 0.55 words per token, and not the usual three quarters.
- **The window is a ceiling and not a target.** Every token in it costs money and time, and accuracy can fall as the prompt grows.
- **A tiny share of the window can be a large bill.** Our agent uses about one percent of a million-token window, and at 200,000 calls a day it costs 5,000 dollars a day.
- **Caching the repeated prefix takes 35% off that bill.** Sending 60% of the calls to a cheaper model as well makes it 3.57 times cheaper than at the start.
- **The answer can take longer than the prompt.** At our illustrative rates, 400 output tokens take three times as long as 10,500 input tokens.
- **Every layer needs a number of its own.** Without one, the layer that grows fastest takes the room of the others.

**Have ten minutes?** Read [Section 3](#3-the-three-budgets) for tokens, dollars and seconds, [Section 5](#5-sizing-an-agent-on-an-envelope) for the envelope, and [the case file](#case-file-the-audio-guide) to use both.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 03 - How LLMs actually read context](ctx-003).
>
> **Safe to skip?** You can skip this post if you can estimate a call's tokens, dollars and seconds from its layers without running it, and each layer of your agent already has an enforced token budget.
>
> **After reading, you will be able to:**
>
> - Explain why the same content costs more tokens as code, JSON or non-English text than as English prose, and estimate tokens from a word count.
> - Check that a prompt plus its output reserve fits the context window, treating the window as a ceiling rather than a target.
> - Estimate the cost and latency of a call from its input and output tokens, with and without a cached prefix.
> - Set a per-layer token budget for an agent and identify the layer that breaks it.
> - Decide between a smaller model on a longer prompt and a larger model on a shorter one for a given task.

---

## 1. The question: what is a token, and what does one call spend?

A museum wants an audio guide that answers questions. The curator has read that the newest models take a million tokens at once, and asks you: "Then why don't we just give it the whole catalogue?"

It is a fair question. The answer depends on how much a call can hold, how much it should spend, and what that costs. All of these are counted in tokens.

A **token** is the unit that a provider's tokeniser produces when it splits a text. OpenAI's tokenisers, and many others, are variants of **byte-pair encoding** (BPE), a deterministic and reversible scheme that learns its vocabulary, pieces of words, from a large body of text ([Sennrich et al., 2016](https://arxiv.org/abs/1508.07909)). [Post 03](ctx-003) shows how. Common words become one token, while rare words, names and unusual strings split into several. Spaces are part of the tokens.

OpenAI's ["Tokenizer"](https://platform.openai.com/tokenizer) page gives the usual rule of thumb: in common English text, a token is about three quarters of a word, so 100 tokens are about 75 words. [`count_tokens.py`](codebox) tests that with two of OpenAI's encodings, `cl100k_base` with a vocabulary of 100,277 tokens and `o200k_base` with 200,019. A support ticket of 69 words takes 87 tokens under both, or 0.79 words per token. So far, so good.

> **Predict first.** The same ticket can also be written as indented JavaScript Object Notation (JSON). As prose it has 356 characters and takes 87 tokens. As JSON it has 517 characters. How many tokens does the JSON take?
>
> - **A.** About 90, because it is the same ticket
> - **B.** About 125, in line with the characters
> - **C.** About 180, twice as many as the prose

<details>
<summary>Check your prediction</summary>

**C.** It takes 183 tokens, 2.10 times the prose. Characters predict too few, because quotes, braces, keys and indentation split into many small tokens. The JSON also holds two product codes that the prose leaves out. Without them it still took 156 tokens when we counted.

</details>

![Two bar charts of measured token counts. Left, one support ticket written three ways: prose 87 tokens, a Python dictionary 148, 1.70 times the prose, and indented JSON 183, 2.10 times, the same under cl100k_base and o200k_base. Right, one customer message: English 14 tokens under both encodings, Hindi 61 under cl100k_base and 22 under o200k_base.](diagrams/02-same-content-tokens.svg)

*The shape of a text changes its token count, and so do its language and the vocabulary that splits it.*

<details>
<summary>Show the script's output</summary>

```text
the same ticket, three shapes (characters, then tokens per encoding):
  prose    356 chars    87 (1.00x prose)    87 (1.00x prose)
  python   425 chars   148 (1.70x prose)   148 (1.70x prose)
  json     517 chars   183 (2.10x prose)   183 (2.10x prose)
```

</details>

One customer message has 57 characters in English and 57 in Hindi. In English it takes 14 tokens under both encodings. In Hindi it takes 61 under `cl100k_base` and 22 under the newer `o200k_base`. For a budget, all this means three things:

1. **Code and structured data cost more per fact than prose.** At the ratio of our ticket, a record that fills 20,000 tokens as prose would need about 42,000 as indented JSON.
2. **Other languages can cost more than English, and how much depends on the tokeniser.** Price a bilingual support agent on its English traffic, and you underestimate its Hindi conversations, by an error that changes with the vocabulary.
3. **Counting words is not counting tokens.** Our counts belong to OpenAI's encodings, which its `tiktoken` library implements. Claude and Gemini have tokenisers of their own.

> **Watch out.** The three-quarters rule does not fit the current Claude models. Anthropic's ["Models overview"](https://platform.claude.com/docs/en/models/overview) puts a million tokens at roughly 555,000 words on the tokeniser used since Claude Opus 4.7, against 750,000 before it. That is about 0.55 words per token, so a prompt planned with the old rule comes out about a third longer.

Before you quote a number to anyone with a budget, get it from the provider's own counter: `tiktoken` for OpenAI's models, Anthropic's endpoint for ["Token counting"](https://platform.claude.com/docs/en/build-with-claude/token-counting) for Claude, and Google's `count_tokens` for Gemini.

> **Tip.** If a model has to read JSON, send it without indentation or spaces between the items. Under `o200k_base`, our ticket then took 118 tokens and not 183, with nothing lost.

---

## 2. The context window

The **context window** is the most tokens that one call may hold. On Claude, that is input *and* output together. Anthropic's ["Context windows"](https://platform.claude.com/docs/en/build-with-claude/context-windows) page says that everything in the request counts: the system prompt, every message and the tool definitions. The output counts too, with any thinking the model does first, and so do tokens read from a cache.

These are the limits of the three Claude models that this series uses as running examples, and two others, from "Models overview" and Google's ["Long context"](https://aistudio.google.com/docs/long-context) page (both consulted 23 December 2026):

| Model | Window (tokens) | Longest output (tokens) |
|---|---|---|
| Claude Opus 5.6, Claude Sonnet 5.6, Claude Haiku 5.5 | 1,000,000 | 128,000 |
| Claude Haiku 4.5, an older model | 200,000 | 64,000 |
| Many Gemini models | 1,000,000 or more | varies by model |

Windows change, so check the page on the day you design. On Anthropic's application programming interface (API), what happens at the limit depends on which side overflows:

- **The input alone is too long.** Every model rejects the request with the error "prompt is too long".
- **The input fits, but the input plus `max_tokens` does not.** `max_tokens` is the limit that you set on the output. Claude 4.5 and newer models accept the request. If the answer reaches the end of the window, it stops there, with the stop reason `model_context_window_exceeded`. Earlier models reject the request.

So on newer models, the second kind of overflow gives you half an answer and no error.

**Input and output share the window.** If you reserve 20,000 tokens of a million for the answer, 980,000 are left for the input (illustrative numbers). This **output reserve** is easy to size badly.

> **Find the mistake.** A design document for an assistant on Claude Sonnet 5.6 says: "The window holds 1,000,000 tokens. We reserve 15 percent, 150,000 tokens, for the answer. That leaves 850,000, so we will fill 850,000 with context."

<details>
<summary>Show the mistake</summary>

**There are two.** The model writes at most 128,000 tokens in one answer, so part of the reserve can never be used. A reserve should follow from the longest answer you need, and not from a share of the window. The second mistake costs more: "that leaves 850,000" says what is possible, and "so we will fill it" does not follow from it.

</details>

**The window is a ceiling and not a target.** Post 03 has the evidence. Attention spreads over more tokens, and the models that Liu et al. tested used information in the middle of a long input less reliably (["Lost in the Middle"](https://arxiv.org/abs/2307.03172), 2023). Anthropic's page says it too: as the token count grows, "accuracy and recall degrade". Our working rule, a heuristic and not a measured threshold, is to plan for a fraction of the advertised window and to test before relying on the rest.

> **Watch out.** In a large window, answers are more likely to be cut off by your own setting. If `max_tokens` is too low, the answer ends in mid-sentence with the stop reason `max_tokens`, and nothing in the input looks wrong. Thinking spends from the same allowance, so leave room for it too.

One call of our support agent takes 10,900 of a million tokens. If the window does not stop it from growing, what does?

---

## 3. The three budgets

Three budgets constrain every call at once, and a feature can respect one and still fail on the others.

### Tokens

The **token budget** is the number of *input* tokens that you choose to spend per call. The window sets its upper limit, but cost and latency usually stop you much earlier. As starting points (illustrative, not measured):

- 8,000 to 16,000 input tokens for an interactive assistant;
- 50,000 to 100,000 for a background agent that works for an hour;
- up to 200,000 for analysing documents in a batch.

### Dollars

The **cost budget** is what the tokens cost. Input and output have separate prices, and a **cache read**, input that the provider has recently processed and kept, has a third (Section 5). These are Anthropic's rates in dollars per million tokens (["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing), consulted 23 December 2026):

| Tier | Model | Input | Output | Cache read |
|---|---|---|---|---|
| Frontier | Claude Opus 5.6 | 4.00 | 20.00 | 0.20 |
| Mid | Claude Sonnet 5.6 | 2.00 | 10.00 | 0.10 |
| Cheap | Claude Haiku 5.5, prompts up to 100,000 tokens | 0.10 | 0.50 | 0.01 |

The ratios matter more than any single price:

- **Output against input.** In every row, an output token costs five times an input token. A short prompt with a long answer can cost more than a long prompt with a short one.
- **Tier against tier.** The frontier model's input costs forty times the cheap model's.
- **Cached against new.** A cache read costs a twentieth of the input price on Opus and Sonnet, and a tenth on Haiku.

As for the curator's wish: filling the window of Claude Sonnet 5.6 with input would cost 2 dollars for each question, or 10 cents once it is cached. One whole call of our support agent costs two and a half cents.

> **Watch out.** Claude Haiku 5.5 becomes five times as expensive when the prompt passes 100,000 tokens: 0.50 dollars for input, 2.50 for output and 0.05 for a cache read, on the whole request. A price is only complete with its model, its date and, here, the length of the prompt.

### Seconds

The **latency budget** is how long the user, or the service that called you, will wait. The time of a call has two parts ([Pope et al., 2022](https://arxiv.org/abs/2211.05102)). **Prefill** reads the whole prompt, and **decode** writes the answer one token at a time. With $N_{\text{in}}$ input tokens, $N_{\text{out}}$ output tokens, and the times $t_{\text{prefill}}$ and $t_{\text{decode}}$ per token,

$T \approx N_{\text{in}} \, t_{\text{prefill}} + N_{\text{out}} \, t_{\text{decode}}$.

Per token, prefill is much faster, because the prompt's tokens are processed together, while each output token waits for the one before it.

> **Predict first.** Our support agent sends 10,500 input tokens and gets 400 back. Suppose that prefill takes 0.2 milliseconds per token and decode takes 16. Where does the time go?
>
> - **A.** Mostly into writing the answer
> - **B.** Mostly into reading the prompt, which is 26 times longer
> - **C.** About equally into both

<details>
<summary>Check your prediction</summary>

**A.** Prefill takes $10{,}500 \times 0.2 = 2{,}100$ milliseconds and decode $400 \times 16 = 6{,}400$. The prompt is 26 times longer, but each output token takes 80 times as long as an input token. At these rates, the prompt dominates only when it is more than 80 times the output.

</details>

[`envelope.py`](codebox) repeats this for three classes of model. The rates show the shape, and none of them is measured:

![Three horizontal bars for one call of 10,500 input and 400 output tokens at illustrative rates, prefill plus decode: cheap 1.05 plus 3.20 seconds, 4.25 in all; mid 2.10 plus 6.40, 8.50; frontier 4.20 plus 12.80, 17.00.](diagrams/03-latency-split.svg)

*In each class, the 400 tokens of the answer take three times as long as the 10,500 tokens of the prompt.*

<details>
<summary>Show the script's output</summary>

```text
latency of one call (10500 in, 400 out), illustrative rates:
  class      prefill ms/tok  decode ms/tok  prefill s  decode s  total s
  cheap                0.1            8.0       1.05      3.20     4.25
  mid                  0.2           16.0       2.10      6.40     8.50
  frontier             0.4           32.0       4.20     12.80    17.00
  prefill and decode take equal time when the prompt is 80 times the output
```

</details>

To make a call finish sooner, shorten the answer first, unless the prompt is very long. **Streaming**, which shows the tokens as they are written, hides decode. It cannot hide prefill, because the first token waits until the whole prompt has been read. So an agent with a long context is slow to start even when it streams, and slower still when the model thinks first, as Claude Opus 5.6 and Sonnet 5.6 always do. At the mid rate, a full window would take 200 seconds to read.

Real rates vary with provider, model, load and hardware, so measure before you promise.

---

## 4. The triangle

The three budgets pull against quality and against each other. On a task that is hard enough to need a strong model, you can favour two corners of the triangle at the expense of the third:

- **Cheap and fast, at lower quality.** A cheap model on a small prompt. This suits high-volume classification, intent detection and simple extraction.
- **Cheap and good, but slow.** A frontier model with prompt caching, batch processing or off-peak runs. This suits nightly analytics.
- **Fast and good, but expensive.** A frontier model on a focused prompt, with cache hits and reserved capacity. This suits what the users of a paid product wait for.

On an easy task, a cheap model may be good enough, and then you give up very little. When somebody claims all three corners for a hard task, check whether they compared it with an older generation of models, or measured a configuration that is not in production.

> **Tip.** Choose the corner per workflow and not per company. In a coding agent, "explain this stack trace" should be fast and good. "Summarise the last 200 turns" is maintenance, so it can be cheap and slow. Tune a nightly job for speed, and you pay for the wrong thing.

---

## 5. Sizing an agent on an envelope

Now we can size the support agent. Some of its tools come through the Model Context Protocol (**MCP**, [post 15](ctx-015)), an open protocol that connects a model to tool servers. Its chunks come from retrieval-augmented generation (**RAG**, [post 11](ctx-011)), which fetches the most relevant pieces of text for each turn. The token counts are illustrative:

| Layer | What it holds | Tokens per call |
|---|---|---|
| 01 System prompt | identity, format, rules | 3,000 |
| 02 Tools and MCP descriptions | the schemas of 8 tools | 1,600 |
| 03 Memory and state | user profile, summary of 5 earlier tickets | 1,200 |
| 04 Retrieved chunks | top 5 chunks, 500 tokens each | 2,500 |
| 05 Conversation history | the session so far, compressed | 2,000 |
| 06 User instruction | the customer's message | 200 |
| **Input total** | | **10,500** |
| Output | a short reply, thinking included | 400 |

On Claude Sonnet 5.6, the input of one call costs $10{,}500 \times 2 / 10^6 = 0.021$ dollars and the output $400 \times 10 / 10^6 = 0.004$. Together that is 0.025 dollars, two and a half cents.

Suppose there are 10,000 conversations a day, with 4 turns each and 5 model calls per turn for sub-agents and tool replies (illustrative). That makes 200,000 calls and 5,000 dollars a day, or 150,000 dollars over 30 days, before any infrastructure. The agent uses about one percent of its window, and "just call the API" has become an engineering project.

> **Predict first.** You can make one change today: cache layers 01 and 02, which are 44% of the input, or send the simplest 60% of the calls to Claude Haiku 5.5, without a cache. Which saves more?
>
> - **A.** Caching, because it helps on every call
> - **B.** Sending calls to the cheaper model, although 40% stay
> - **C.** Both save about the same

<details>
<summary>Check your prediction</summary>

**B.** Caching brings the day down to 3,252 dollars. On Haiku, a call costs 0.00125 dollars without a cache. With 40% of the calls still at 0.025, the average is 0.01075, or 2,150 dollars a day. A cached prefix is still followed by 5,900 new input tokens and an answer at full price. A cheaper model lowers the price of everything. Whether its answers are good enough is a separate question.

</details>

**Cache the prefix.** The first 4,600 tokens, layers 01 and 02, are identical on every call. On Anthropic's API, a cached prefix lives for five minutes by default, and each read renews it at no extra cost (["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching), consulted 23 December 2026). Under steady traffic it stays warm, so nearly every call reads it. In one call, the prefix then costs $4{,}600 \times 0.10 / 10^6 = 0.00046$ dollars, the other 5,900 input tokens cost 0.0118, and the output still costs 0.004. Together that is 0.01626 dollars.

The day falls from 5,000 to 3,252 dollars, a saving of 35.0 percent from one decision about layout: a stable prefix, placed first. Writes of the prefix are rare enough to round away here, and [post 05](ctx-005) prices them in full.

**Route the simple calls.** Now send 60 percent of the calls (an illustrative share) to Claude Haiku 5.5 as well, with the same prefix cached there. Such a call costs 0.000836 dollars, the average over all calls is 0.007006, and the day costs about 1,401. That is 57 percent less than with caching alone, and 3.57 times cheaper than at the start. Whether quality holds on the routed calls is a question for an evaluation set ([post 20](ctx-020)), not an assumption.

The whole envelope fits in one short function of [`envelope.py`](codebox):

```python
def call_cost(layers, price_in, price_out, cache_read, out_tokens,
              cached_prefix=0):
    """Cost of one LLM call in dollars.
    layers: {name: input_tokens}; price_* in $ per 1M tokens;
    cached_prefix: leading tokens billed at cache_read x price_in."""
    total_in = sum(layers.values())
    billable_in = total_in - cached_prefix
    return (cached_prefix / 1e6 * price_in * cache_read
            + billable_in / 1e6 * price_in
            + out_tokens / 1e6 * price_out)
```

<details>
<summary>Show the script's output</summary>

```text
calls per day: 200000
                         per call    per day   per 30 days
  uncached, Sonnet 5.6    0.025000    5000.00    150000.00
  cached prefix           0.016260    3252.00     97560.00
  cached, Haiku 5.5       0.000836     167.20      5016.00
  routed 60% to Haiku     0.007006    1401.12     42033.60

caching saves 35.0% of the uncached bill
caching plus routing is 3.57 times cheaper than the uncached bill
```

</details>

> **Watch out.** Do not forecast from the input alone. In our call, the output is under 4 percent of the tokens and 16 percent of the uncached bill. Where answers are long, it can be most of the bill.

### What prompt caching does and does not do

Prompt caching, also called prefix caching, stores the state that the model computed for a prefix, the **key-value (KV) cache** of [post 03](ctx-003). A later call with the same prefix reuses it. On Anthropic's "Prompt caching" page, three rules decide whether that helps you:

- **Only an identical prefix is reused.** One changed token ends the reusable part at that point. So the system prompt and the tool schemas go first, and the user's message and freshly retrieved chunks go last.
- **There is a minimum length.** It is 512 tokens for our three running models, which the 4,600-token prefix easily clears, and 4,096 for Claude Haiku 4.5.
- **It expires, and writing costs extra.** Caching pays only when the prefix is read again in time ([post 05](ctx-005)).

> **Watch out.** A prefix below the minimum is not cached, and no error tells you. If `cache_creation_input_tokens` and `cache_read_input_tokens` in the `usage` block are zero on every call, the saving in your forecast does not exist.

You mark the end of the stable prefix with `cache_control`, here after layers 01 and 02. The automatic option marks the last block of the request instead. That suits a growing conversation. Our agent changes that block on every call, so it would pay for a write each time and never read it. Other providers have their own rules. One habit helps with all of them: **order the context from stable to volatile, so that the unchanging tokens sit in front.**

---

## 6. Setting per-layer budgets

The envelope holds only while the layers keep their sizes, so each layer needs a budget that the code enforces. These starting shares of the input budget are our own illustrative defaults, not measured optima:

| Layer | Default share | Why |
|---|---|---|
| 01 System prompt | 5 to 15 percent | it competes with the evidence for attention on every call |
| 02 Tools and MCP descriptions | 5 to 15 percent | above this, select tools for each call ([post 15](ctx-015)) |
| 03 Memory and state | 5 to 10 percent | recall a few relevant facts, or memory crowds out the rest |
| 04 Retrieved chunks | 20 to 40 percent | the layer you can vary most; fit the number of chunks to the budget |
| 05 Conversation history | 10 to 30 percent | summarise at a trigger well below the limit ([post 12](ctx-012)) |
| 06 User instruction | 1 to 5 percent | the smallest layer, although it is the reason for the call |

The output reserve stands apart. Set `max_tokens` to the longest answer the task needs, plus room for thinking, and do not trust the model to be brief. The exact percentages matter less than *having* a number for each layer and checking it on every call:

![The support agent's share of the input for each layer, against its default band. Outside the band: 01 System prompt 28.6 percent, 02 Tools and MCP descriptions 15.2 and 03 Memory and state 11.4. Inside: 04 at 23.8, 05 at 19.0 and 06 at 1.9 percent.](diagrams/04-layer-shares.svg)

*A budget for each layer turns "the prompt feels long" into the name of a layer and a number.*

<details>
<summary>Show the script's output</summary>

```text
layer                            tokens  share  default
  01 System prompt                 3000  28.6%  5-15%  outside
  02 Tools and MCP descriptions    1600  15.2%  5-15%  outside
  03 Memory and state              1200  11.4%  5-10%  outside
  04 Retrieved chunks              2500  23.8%  20-40%
  05 Conversation history          2000  19.0%  10-30%
  06 User instruction               200   1.9%  1-5%
  input total                     10500
  output                            400
```

</details>

Take today's 10,500 tokens as the input budget, and our agent breaks three of the defaults. The system prompt takes 28.6 percent of the input, nearly twice the top of its band. In the cached prefix this costs little money, but it still takes room, and attention away from the evidence in layer 04.

> **Find the mistake.** A teammate doubles the retrieved chunks from 5 to 10, so layer 04 grows from 2,500 to 5,000 tokens. The check runs again, and now only the system prompt is outside its band. The teammate writes: "Three warnings are down to one. The prompt is healthier."

<details>
<summary>Show the mistake</summary>

**No layer got smaller.** The input grew from 10,500 to 13,000 tokens, so every other layer is now a smaller share of a larger total. Layers 02 and 03 slipped back into their bands, at 12.3 and 9.2 percent, without losing a token. Shares are meant as parts of a budget that you fixed beforehand. Fix the total first, turn each band into a number of tokens, and check against that.

</details>

> **Watch out.** Retrieved chunks and history often grow on their own. Without a cap, the cost per call climbs turn after turn, and the first token arrives later and later, until the provider rejects the prompt as too long. With a million tokens that takes a while, and you pay for all of it.

---

## 7. Picking a model: a one-page decision

These five questions are a heuristic for common cases. Stop at the first that gives a clear answer.

1. **Does the task need strong reasoning?** Multi-step planning, writing code, hard mathematics, an unfamiliar field: take the frontier tier.
2. **Is it a short, well-defined extraction or classification?** Take the cheap tier, and check its quality on an evaluation set.
3. **Is the input long but the task simple?** For a summary of a long report, take a cheap model whose window holds the input.
4. **Is the input short but the task hard?** To plan a refactoring, take the frontier tier with a small prompt, so that your money pays for reasoning and not for reading.
5. **Does a user wait for it?** Take the mid tier with streaming, and a latency budget that falls back to a cheaper model on timeout.

Questions 3 and 4 settle the choice between a smaller model on a longer prompt and a larger model on a shorter one: the smaller if the difficulty lies in the amount of input, the larger if it lies in the reasoning. The price step of Claude Haiku 5.5 does not overturn this: above 100,000 tokens it still costs a quarter of Claude Sonnet 5.6 per token.

Two common patterns have names. In a **cascade**, the cheap model tries first, and the frontier model takes over only when a check ([post 20](ctx-020)) flags the answer. In **plan and execute**, a frontier model writes the plan once and cheaper models carry out the steps. Both aim to lower the average cost and keep the frontier model for the cases that need it.

---

## 8. Make it run: the two snippets

Both scripts are in the [code panel](codebox), and neither calls a model. [`count_tokens.py`](codebox) prints the counts of Section 1, and [`envelope.py`](codebox) the numbers of Sections 3, 5 and 6. The same arithmetic sizes any other agent from its layers, rates and traffic.

> **Tip.** Check an envelope twice. Count a real prompt with the provider's own counter, and read the rates from its price page, with the date. Once the agent runs, compare it with the `usage` block of each response. If the input is twice what you planned, look for JSON that you counted as words.

---

## Case file: the audio guide

Back to the museum, which is invented, as are its numbers. Written as English prose, its catalogue would have 540,000 words. The curator sends you the export, a file of indented JSON, and asks again: why not send everything?

> **Case question 1.** The guide will run on Claude Sonnet 5.6. Does the export fit into one call?
>
> - **A.** Yes, at about 720,000 tokens, with more than a quarter of the window to spare
> - **B.** Only just, at about 970,000 tokens
> - **C.** No, it needs far more than the window holds

<details>
<summary>Check your answer</summary>

**C.** On this tokeniser, a million tokens hold about 555,000 words of prose, so the catalogue as prose would already need about 970,000. Indented JSON took about twice the tokens of prose in our measurement. That was one ticket under another tokeniser, so get a usable count from the provider's counter. But the JSON would have to cost almost nothing extra to fit. Answer A uses the three-quarters rule, and both A and B forget the format.

</details>

So the guide retrieves five entries for each question. After a trial weekend, you compare your plan with the averages in the logs:

| Layer | Planned | Measured |
|---|---|---|
| 01 System prompt | 1,200 | 1,200 |
| 02 Tools | 800 | 800 |
| 03 Memory: room and language | 300 | 300 |
| 04 Retrieved: five entries | 2,000 | 4,200 |
| 05 Conversation history | 2,000 | 2,400 |
| 06 The visitor's question | 100 | 100 |
| **Input total** | **6,400** | **9,000** |

A visitor stands in front of a painting with headphones on. You allow 1.5 seconds for reading the prompt, and the model's thinking comes on top. The guide streams its 200-token answers and caches nothing yet. Assume 0.2 milliseconds per input token and 16 per output token.

> **Case question 2.** Which single change brings the reading back under 1.5 seconds?
>
> - **A.** Send the five entries as prose, as you had planned.
> - **B.** Cap the history at the planned 2,000 tokens.
> - **C.** Halve the answers to 100 tokens, because decode is the slow part.

<details>
<summary>Check your answer</summary>

**A.** Reading now takes $9{,}000 \times 0.2 = 1{,}800$ milliseconds. Layer 04 still holds five entries, but at 2.1 times the plan, which is what the JSON format did to our ticket. Take those 2,200 tokens out, and 6,800 are left, or 1,360 milliseconds. Capping the history gives 1,720. Halving the answers saves 1,600 milliseconds, all of them after the reading.

</details>

<details>
<summary>Close the case</summary>

Tell the curator that the catalogue does not fit. Even a part that fills the window would cost 2 dollars a question, or 10 cents from a cache, and accuracy can fall as the window fills. Send a few entries as prose. Give layers 04 and 05 a cap in tokens that the code enforces. Then cache the 2,000 tokens of layers 01 and 02, which shortens the wait again. Count real entries before you promise anything, in each language that the guide speaks.

</details>

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Estimating tokens from a word count when the prompt is JSON, code, another language or a newer tokeniser.
2. Filling the window because it is there, although you pay for every token and accuracy can fall.
3. Treating tool schemas as free, although our agent's eight tools take 1,600 tokens on every call.
4. Quoting a price without its model, its date and the length of the prompt.
5. Using one model for every call, although many calls are easy.
6. Checking each layer's share and forgetting the total.

---

## Further reading

- OpenAI, *["Tokenizer"](https://platform.openai.com/tokenizer)* and the [`tiktoken`](https://github.com/openai/tiktoken) library: the three-quarters rule and the encodings counted in Section 1.
- Anthropic, *["Token counting"](https://platform.claude.com/docs/en/build-with-claude/token-counting)* documentation: counting Claude's tokens before you send a request.
- Anthropic, *["Models overview"](https://platform.claude.com/docs/en/models/overview)* and *["Context windows"](https://platform.claude.com/docs/en/build-with-claude/context-windows)* (consulted 23 December 2026): the limits, the words per million tokens, and the overflow behaviour of Section 2.
- Google, *["Long context"](https://aistudio.google.com/docs/long-context)* (Gemini API documentation, consulted 23 December 2026): Gemini's window sizes.
- Anthropic, *["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing)* and *["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)* (consulted 23 December 2026): the rates of Section 3 and the cache rules of Section 5.
- Ji, Y. (Manus), *["Context Engineering for AI Agents: Lessons from Building Manus"](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)* (July 2025): the hit rate, and the stable prefix that keeps it high.
- Sennrich, R. *et al.*, *["Neural Machine Translation of Rare Words with Subword Units"](https://arxiv.org/abs/1508.07909)* (2016): byte-pair encoding for pieces of words.
- Pope, R. *et al.*, *["Efficiently Scaling Transformer Inference"](https://arxiv.org/abs/2211.05102)* (2022): prefill and decode.
- Liu, N. F. *et al.*, *["Lost in the Middle: How Language Models Use Long Contexts"](https://arxiv.org/abs/2307.03172)* (2023): facts in the middle of a long input.

---

## What to read next

- **[Post 05 - The economics of context: pricing, caching, and latency](ctx-005):** prices the same agent in full, with cache writes, latency and cost guardrails.
- **[Post 12 - Compress strategies](ctx-012):** what to do when the history or the retrieved chunks break their budget.
