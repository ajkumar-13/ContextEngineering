# 03 - How LLMs actually read context

> **TL;DR.** A large language model (LLM) can be handed the right fact and still answer as if it had never seen it. To see how that happens, we follow a prompt into the model: how text is split into tokens, how attention connects them, where their order comes from, and what is stored for the next call. Together, the four give one rule for laying out a prompt.

![Four cards from text to answer: tokens; vectors with positions; attention, a triangle in which each token looks back; the next token. Below attention, the KV cache of stored keys and values.](diagrams/00-from-text-to-next-token.svg)

*The way of a prompt through the model. Sections 2 to 7 follow it from left to right.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **The model receives tokens and not letters.** Inside a sentence, "strawberry" is a single token in one of OpenAI's encodings. That makes questions about its letters hard.
- **Attention only looks back.** What the model computes for a token depends on that token and the ones before it.
- **Position matters.** In a 2023 test with 20 documents, GPT-3.5-Turbo scored 75.8% with the answer in the first document and 53.8% with it in the tenth. With no documents at all, it scored 56.1%.
- **A stable beginning can be reused.** If two calls start with the same tokens, the provider can reuse the stored work. One changed token ends the match, and with one breakpoint nothing is reused.
- **A perfect needle test shows that a model can find one planted sentence.** It does not show that the model can combine several.
- **So:** stable instructions first, a short middle with the best evidence at its edges, and the question last.

**Have ten minutes?** Read [Section 5](#5-lost-in-the-middle-measured) for the position effect, [Section 7](#7-the-kv-cache-and-why-prefix-caching-exists) for the cache, and [the case file](#case-file-eight-minutes-to-six) to use both.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 02 - The six layers of context](ctx-002).
>
> **Safe to skip?** You can skip this post if you can explain tokens, causal self-attention, rotary position embeddings, the lost-in-the-middle result and the KV cache in a sentence each, and say what each means for the order of a prompt.
>
> **After reading, you will be able to:**
>
> - Explain in one sentence each what tokens, attention, positions, and the KV cache are.
> - Predict where in a long prompt a model is likely to under-use information, and place content to avoid it.
> - Decide which part of a prompt a prefix cache can reuse on the next call, and why one changed token ends the reuse.
> - Count the tokens of a string with tiktoken and explain why questions about single letters are hard for a model.
> - State what a needle-in-a-haystack score measures and what it does not.

---

## 1. The question: what does a model do with the window?

It is 17:52 in a radio newsroom, and the bulletin goes out at six. An assistant has the day's forty wire reports in its prompt. The editor asks how many people were hurt in the harbour fire. "No figure has been released," says the assistant.

The editor scrolls through the prompt. There it is, in the twenty-first report: eight people.

The newsroom is invented. But facts do go unused in the **context window**, the space for everything a model reads on one call. So what does a model do with its window?

[Post 02](ctx-002) split the window into six layers, from layer 01, the system prompt, to layer 06, the user instruction. It put the stable layers first and the user's question last. Here we find out why that order pays, in what a prompt costs and in what the model recalls.

---

## 2. From characters to tokens to vectors

Before the model sees your text, a **tokeniser** cuts it into pieces called **tokens**. The step is deterministic: the same text always gives the same tokens.

The tokenisers of the GPT family, and of many other models, are variants of **byte-pair encoding** (BPE, [Sennrich et al., 2016](https://arxiv.org/abs/1508.07909)). BPE starts from single symbols, finds the pair that most often stands side by side in a large body of text, merges it into one new symbol, and repeats. Common words end up as single tokens, while rare strings fall apart into fragments.

OpenAI's ["Tokenizer"](https://platform.openai.com/tokenizer) page gives a rule of thumb for common English text: one token is about four characters, or three quarters of a word. Code, other languages and punctuation differ.

> **Watch out.** Counting words is not counting cost. A budget of "about 3,000 words" goes wrong when the prompt is full of code and JSON (JavaScript Object Notation), which can need far more tokens than the rule predicts ([post 04](ctx-004)).

[`tokens.py`](codebox) shows the pieces of four strings, with OpenAI's library `tiktoken`:

```python
import tiktoken

enc = tiktoken.get_encoding("o200k_base")  # the encoding tiktoken uses for GPT-4o

TEXTS = ["context engineering", "strawberry", " strawberry", "tokenisation"]

for text in TEXTS:
    ids = enc.encode(text)
    pieces = [enc.decode([i]) for i in ids]
    unit = "token" if len(ids) == 1 else "tokens"
    print(f"{text!r:23} {len(text):2} characters -> {len(ids)} {unit}: {pieces}")
```

> **Predict first.** At the start of a string, "strawberry" is split into three tokens: `st`, `raw` and `berry`. The third string has a space in front of the word, as it would inside a sentence. How many tokens is it?
>
> - **A.** One
> - **B.** Three, because the word is the same
> - **C.** Four, because the space needs a token too

<details>
<summary>Check your prediction</summary>

**A.** The space becomes part of the token, and `' strawberry'` is one entry in the vocabulary. In running text, most words follow a space, so that form is the common one, and BPE gives common strings a token of their own.

</details>

![Four strings as rows of character cells with their tokens beneath: strawberry splits into st, raw and berry; the same word after a space is one token; context engineering is two tokens; tokenisation is token and isation.](diagrams/02-tokens-not-letters.svg)

*The model receives the lower row of each pair. A leading space changes the split.*

<details>
<summary>Show the script's output</summary>

```text
'context engineering'   19 characters -> 2 tokens: ['context', ' engineering']
'strawberry'            10 characters -> 3 tokens: ['st', 'raw', 'berry']
' strawberry'           11 characters -> 1 token: [' strawberry']
'tokenisation'          12 characters -> 2 tokens: ['token', 'isation']
```

</details>

Asked how many r's are in "strawberry", chat models have been seen to answer two. The model never receives the ten letters `s-t-r-a-w-b-e-r-r-y`. With this encoding, it receives one token or three. Counting letters, reversing a word or spelling it out is harder than it looks, because the letters are not in the input.

Next, each token is replaced by its **embedding vector**, a list of learned numbers. Its length is the model's hidden dimension, $d$, which runs to thousands in large models. An input of $N$ tokens becomes a matrix of shape `[N, d]`, one row for each token.

Everything the model computes comes from that matrix and its fixed weights. There is no separate memory to consult. The rows are the context window, and choosing them and their order is context engineering.

---

## 3. Self-attention, in one paragraph

**Self-attention** is the step in which tokens exchange information. In each layer, every token computes three vectors from its own: a **query** (what am I looking for?), a **key** (what do I offer?) and a **value** (what do I pass on?). The token compares its query with the keys of the tokens it may attend to, by a dot product. A softmax turns the scores into weights that sum to one. The result is the sum of the values, each multiplied by its weight.

Several such **heads**, each with its own three vectors, run side by side, a small feed-forward network follows, and a large model stacks dozens of these layers.

In the decoder-only models behind today's chat applications, a token may attend only to itself and the tokens before it. This rule is the **causal mask**.

**The prompt is still read in parallel.** In the first pass, called **prefill**, the model computes all its positions at once. From the last token's vector it computes a probability for each possible next token. Only the answer is produced one token at a time.

> **Predict first.** The newsroom's prompt holds forty reports, and then the editor's question. While the model computes the third report, what can it take from the question?
>
> - **A.** Everything, because the whole prompt is processed in parallel
> - **B.** Nothing
> - **C.** A little, because the question is far away

<details>
<summary>Check your prediction</summary>

**B.** The question stands after the third report, so the causal mask hides it. "In parallel" means that all positions are computed at the same time, and not that all of them see each other. The question's own tokens do look back at all forty reports, and that is where question and evidence meet.

</details>

![An 8 by 8 grid, a row and a column for each token. Each row is shaded up to its own column, a triangle. Rows 1 to 5, in blue, use only tokens 1 to 5. Rows 6 to 8, in purple, look back at everything before them.](diagrams/04-causal-mask.svg)

*Each row shows what one token can see.*

**Attention looks back, never forward.** Text added at the end of a prompt changes nothing that was computed before it. The cache in Section 7 depends on this.

**Attention is broad, and its work is quadratic.** Every token can reach every earlier one. For that, $N$ tokens need about $N^2/2$ query-key products per head and layer, the shaded half of the square. If you double the input, this part of the work roughly quadruples. Your bill grows only in step with the tokens, but a long prompt can keep you waiting.

---

## 4. Positions: where order comes from

Apart from the causal mask, nothing in attention says which token came first or how far apart two tokens are. Yet `"man bites dog"` is news and `"dog bites man"` is not. So transformers add a **positional encoding**. Two designs show the idea:

- **Rotary position embeddings (RoPE)**, used by many current models, rotate each token's query and key by angles proportional to its position. Position then enters the score only as the distance between two tokens ([Su et al., 2021](https://arxiv.org/abs/2104.09864)).
- **Attention with Linear Biases (ALiBi)** subtracts a penalty from each score, and the penalty grows with the distance between the two tokens ([Press et al., 2022](https://arxiv.org/abs/2108.12409)).

A model learns to use the positions that it saw in training. Suppose that it was trained on inputs of up to 8,192 tokens (an illustrative length). Then it has only ever used positions 0 to 8,191. Give it 100,000 tokens, and every position from 8,192 on is new to it. Quality there tends to fall the further the input goes.

Vendors close this gap with more pre-training and fine-tuning on long inputs, and with position interpolation, which rescales RoPE's rotation frequencies to fit a longer input into the range the model knows.

But the editor's forty reports would fit easily into a current model. Can position matter inside the trained length, too?

---

## 5. Lost in the middle, measured

Liu and colleagues from Stanford University, the University of California, Berkeley and Samaya AI tested this ([2023](https://arxiv.org/abs/2307.03172)). They gave a model a question from NaturalQuestions-Open and 10, 20 or 30 documents. One held the answer. The others were **distractors**, passages that a search had returned for the same question, as in **retrieval-augmented generation** (RAG). Then they moved the right document from place to place.

Six models took the main test: MPT-30B-Instruct, LongChat-13B (16K), GPT-3.5-Turbo and its 16K version, and Claude-1.3 and its 100K version. GPT-4 and Llama-2 took smaller extra tests.

> **Predict first.** With 20 documents and the right one in first place, GPT-3.5-Turbo answered 75.8% of the questions correctly. With no documents at all, from memory, it managed 56.1%. What happens with the right document in tenth place?
>
> - **A.** About 75%, because the answer is still in the prompt
> - **B.** About 65%, halfway between the two
> - **C.** Below 56%, worse than with no documents

<details>
<summary>Check your prediction</summary>

**C.** It scored 53.8%. The answer was in the prompt, and the model did worse than from memory alone. In this order, the nineteen other documents did more harm than the right one did good.

</details>

![A line chart from Liu et al. (2023): accuracy against the position of the answer among 20 documents. GPT-3.5-Turbo falls from 75.8% at position 1 to 53.8% at position 10, below its 56.1% with no documents, and recovers to 63.2% at position 20; Claude-1.3 is flatter.](diagrams/01-lost-in-the-middle.svg)

*Measured, not sketched: only the place of the right document changes.*

From first place to tenth, GPT-3.5-Turbo lost 22.0 points. In twentieth place it recovered to 63.2%. This is the **lost-in-the-middle** effect: accuracy was often highest with the evidence at the start or the end of the input, and dropped in between. Its size depends on the model. Claude-1.3's curve is flatter, from 59.9% in first place to 60.1% in last, with its lowest values between them.

When the task was to look up one key in a long list, GPT-3.5-Turbo and MPT-30B-Instruct again did worst in the middle, while both Claude-1.3 versions were nearly perfect.

### Why the middle?

The paper does not settle the cause, but it clears two suspects:

- **The window was not too short.** For GPT-3.5-Turbo, inputs with 20 documents averaged 2,946 tokens (Table 3), inside its 4K window. The versions with longer windows did no better. So this is not the out-of-range problem of Section 4.
- **Fine-tuning on instructions is not the only cause.** MPT-30B showed the same dip before that training.

> **Watch out.** A larger window makes room for a longer middle. If you fill it because it is there, each call gets slower and dearer, and answers that combine several facts can get worse.

These are models of 2023, so measure the effect on your own. The test also moved documents, and not instructions or questions. As a default, we carry it over in two rules:

1. **Put what matters most at the start or the end.** Layers 01 and 06, the system prompt and the user instruction, already sit there. Background can go between them.
2. **Keep the middle short.** Memory, retrieved chunks and history grow there. Select or compress them ([post 09](ctx-009), [post 12](ctx-012)) before you reach for a bigger window.

> **Tip.** To test your model, put a fact at the end of a prompt of about 20,000 tokens (an illustrative length) and ask for it. Move it to the middle and ask again. Repeat with several facts, because one answer proves little.

---

## 6. Attention sinks

In models such as Llama-2, a large share of the attention goes to the first few tokens, almost whatever they say. [Xiao et al. (2023)](https://arxiv.org/abs/2309.17453) call these positions **attention sinks**.

Their explanation starts from the softmax. The weights have to sum to one, so a query that finds nothing useful must still put its weight somewhere. The first tokens are visible to all later ones, and so they become the default place. When the authors replaced the first four tokens with line breaks, the effect stayed.

This matters when a server keeps the stored state of only the most recent tokens. In the paper, the model collapsed once the first tokens dropped out. The authors' method, StreamingLLM, keeps four initial tokens as well, and then the model stayed stable over millions of tokens, without fine-tuning. Text that has left the window is still forgotten.

Hosted services do not expose this. If you delete the opening words of a prompt, whatever comes first becomes the sink.

> **Watch out.** A large attention weight is not evidence of importance. If your opening words light up in a picture of the attention, you may be looking at the sink. Rewriting them on that evidence is a guess, and it costs you the cached prefix, our next subject.

---

## 7. The KV cache, and why prefix caching exists

### Inside one call

Each new token of the answer needs the keys and values of all the tokens before it. They have not changed, so the server stores them in the **key-value (KV) cache**: two tensors, one for keys and one for values, each of shape `[layers, heads, N, d_head]` in the basic design. Here $N$ is the number of tokens so far, and `d_head` is the length of one key or value in one head.

For the next token, the model computes one query, one key and one value per head and layer, appends the key and the value to the cache, and attends over the cache. The work for a new token then grows with the length of the sequence, and not with its square. Prefill has to fill this cache for the whole prompt, which is why a long prompt delays the first word of the answer.

### Across calls

A second call starts with the same $k$ tokens as the first. Can the server use the stored part again?

1. The key and value of a token are computed from its vector and, with RoPE, its position.
2. In every layer, the causal mask lets that vector depend only on the token itself and the tokens before it.
3. So the keys and values of the first $k$ tokens depend only on those tokens and their positions.
4. If the second call goes to the same model and starts with exactly the same $k$ tokens, their keys and values are the same, and can be reused.

This is **prompt caching**, also called prefix caching. Each provider has its own rules ([post 05](ctx-005) prices them). These are Anthropic's (["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching), consulted 23 December 2026):

- You mark the end of the cached part with a **breakpoint**. Everything up to it must be 100 percent identical. Anthropic puts the tools before the system prompt; we keep our order ([post 02](ctx-002)).
- Reading from the cache costs 0.05 times the input price on Claude Opus 5.6 and Claude Sonnet 5.6, and 0.1 times on Claude Haiku 5.5.
- An entry lives for five minutes, and each use renews it. One hour is available at a higher write price.
- The shortest prefix that can be cached is 512 tokens on these three models, and up to 4,096 on others.

> **Predict first.** Two calls start with the same 109 tokens, and then they differ. The one breakpoint stands after token 99, at the end of layer 02. How many tokens can the second call read from the cache?
>
> - **A.** 99
> - **B.** 109
> - **C.** None, because the calls are not the same

<details>
<summary>Check your prediction</summary>

**A.** The entry ends at the breakpoint. The next ten tokens match too, but no entry holds them. What differs later cannot change what was computed before it.

</details>

Now put the time of the call, with seconds, into the first line of the system prompt. Every token after it was computed with the changed time in view, so its keys and values differ, although the text is the same. [`prefix_reuse.py`](codebox) counts both cases:

![Two panels of two consecutive calls as strips of the six layers, widths to scale. In layout A, 99 tokens of layers 01 and 02 are read from the cache and 67 are computed; in layout B only the first 6 tokens match and all 176 are computed.](diagrams/03-prefix-reuse.svg)

*In B the calls agree for only six tokens. No entry ends there, so nothing can be read.*

<details>
<summary>Show how the script counts, and its output</summary>

```python
def shared_prefix(a: list[int], b: list[int]) -> int:
    """The number of leading tokens two token sequences have in common."""
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n
```

```text
layout A: stable layers first
  call 2: 166 tokens; layers 01 and 02: 99 tokens
  leading tokens identical to call 1: 109
  breakpoint after layer 02: 99 read from the cache, 67 computed
layout B: time of the call in the system prompt
  call 2: 176 tokens; layers 01 and 02: 109 tokens
  leading tokens identical to call 1: 6
  breakpoint after layer 02: 0 read from the cache, 176 computed
```

</details>

These prompts are far below the 512-token minimum, so the counts show the rule and not a bill.

> **Find the mistake.** The assistant gets a call about every two minutes. A developer shortens the first line from "09:14:05" to "09:14" and reports: "The prefix no longer changes every second, so the cache works now."

<details>
<summary>Show the mistake</summary>

**The next call comes in another minute.** With two minutes between calls, "09:14" has become "09:16", and the prefix is new again. A rounded value helps only if it stays the same over many calls. A date would do, with one miss a day. The safer repair is to move the time behind the breakpoint, for example into layer 06.

</details>

So layer 01, the system prompt, and layer 02, the tools and Model Context Protocol (MCP) descriptions, belong at the front. What changes on every call, such as a clock or a request id, goes after the breakpoint.

**A cache also expires.** Steady traffic keeps a prefix warm. With a lifetime of five minutes, a job that calls every ten pays the higher write price every time and never reads.

A miss gives no error, and the answers look fine. You see it in the bill and in the usage numbers: on Anthropic's service, `cache_read_input_tokens` stays at 0.

> **Tip.** Treat the stable prefix as a versioned artefact. Every edit ends the reuse for all the calls that shared it, so collect small changes into one release.

---

## 8. Needle-in-a-haystack, and what it does and does not measure

"But the new model has a perfect score on long inputs," somebody will say. Often they mean the **needle-in-a-haystack** (NIAH) test. It hides one sentence, the needle, in a long document, the haystack, asks the model for it, and reports the accuracy for each length and depth. Greg Kamradt's open harness made it popular in 2023. Model announcements have since reported near-perfect scores at hundreds of thousands of tokens and more.

**It measures recall, and not reasoning.** Finding one planted sentence is about the easiest thing you can ask. It does not show that the model can combine distant facts, notice a contradiction, or use what it found to answer a harder question. Two studies looked further:

- **RULER** ([Hsieh et al., 2024](https://arxiv.org/abs/2404.06654)) adds several needles, tracing, aggregation and question answering. Almost all of its 17 models dropped sharply as the context grew, despite nearly perfect scores on the plain test.
- **"Context Rot"** ([Hong et al., 2025](https://www.trychroma.com/research/context-rot)), from the company Chroma, tested 18 models. Performance fell with the length of the input, and unevenly, even on simple tasks.

**It measures the depths and lengths that were tried.** A good score at one depth does not promise a good score at another. Nor does every test show a weak middle: on its needle task, Chroma found no notable difference between 11 positions.

> **Watch out.** A vendor's needle chart is not the quality of your application at that length. Trust an evaluation of your own task, at the length you will really send ([post 20](ctx-020)).

---

## 9. Putting it together: a placement heuristic

All this gives one rule of placement, which the rest of the series assumes:

| Where | Layers | Why |
|---|---|---|
| Front | 01 System prompt; 02 Tools and MCP descriptions | The same on every call, so a cache can reuse them. A well-used position. |
| Middle | 03 Memory and state; 04 Retrieved chunks; 05 Conversation history | New or longer on every call, so not in the stable prefix. Often the least-used region, so keep it short. |
| End | 06 User instruction | New on every call, so in last place it spoils no prefix. The other well-used position. |

This is the order of [post 02](ctx-002). The same logic holds inside layer 04. If you rank the chunks from best to worst, the weakest gets the place near the end. The **bookend layout** of [post 09](ctx-009) puts the best chunk first and the second best last. It helps most when the history behind the chunks is short.

> **Good to know.** Should the question also stand before the evidence, so that the evidence can "see" it? Liu et al. tried it at both ends. That nearly solved the key-value task and changed little with documents. It is a reasonable extra.

---

## 10. Make it run

Both scripts are in the [code panel](codebox): [`tokens.py`](codebox) for Section 2 and [`prefix_reuse.py`](codebox) for Section 7.

---

## Case file: eight minutes to six

In our invented newsroom, the prompt has 2,000 tokens of instructions and tools, then the day's forty reports in the order of their arrival, about 400 tokens each, then the editor's question. The one figure for the harbour fire is in report 21.

> **Case question 1.** The editor found the figure by hand. What do you change first for tomorrow?
>
> - **A.** Move to a model with a larger window.
> - **B.** Put the question before the reports, and no longer after them.
> - **C.** Send only the reports about the story in question, the best one first and the second best last.

<details>
<summary>Check your answer</summary>

**C.** It takes away most of the distractors and moves the evidence to the edges. The 18,000 tokens already fit, so a larger window repairs nothing. B lets the reports "see" the question, but it gives up the well-used last place, and in the test of Liu et al. even a question at both ends changed little on this kind of task.

</details>

A colleague would keep all forty, sort them by relevance to each question, and put the cache breakpoint after the last one. "They are the same forty reports," says the colleague, "so the cache will pay for them."

> **Case question 2.** The next question is about another story, so another report comes first. How many of the 16,000 report tokens can be read from the cache?
>
> - **A.** All of them, because the forty reports are the same
> - **B.** None of them
> - **C.** About half, because many reports keep their neighbours

<details>
<summary>Check your answer</summary>

**B.** The cache compares sequences and not collections. The first report differs, so everything from there on is new. With a second breakpoint after the instructions, those 2,000 tokens can still be read. In the order of arrival, all questions would share one prefix, and it could be read until the next report comes in. But then the evidence sits wherever it happened to arrive. Here the two goals pull apart, and you have to choose.

</details>

> **Case question 3.** A vendor shows you a new model with perfect needle scores up to a million tokens. A month of reports is about 480,000 tokens. Can the desk send all of them and ask which figures were later corrected?
>
> - **A.** Not on this evidence. Try it on past months whose corrections you know.
> - **B.** Yes. A model that finds any sentence at that length will find the corrections.
> - **C.** No. Every model loses the middle of an input that long.

<details>
<summary>Check your answer</summary>

**A.** A correction is a pair: the first figure, and a later report that contradicts it. The needle test plants one sentence and asks for it back, so it says nothing about pairs. C goes too far the other way. The position effect was measured on certain models and tasks, and this model may do well. Your own past months can tell you.

</details>

<details>
<summary>Close the case</summary>

Select the few reports that belong to the story, put the strongest at the edges, and keep the question last. Cache the instructions and tools, which never change during the day. A handful of reports costs little, so you lose little by leaving them out of the cache. Before you trust the repair, ask it about past days, with the decisive report in different places. One wrong answer at 17:52 is a reason to look, and not yet a measurement.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Estimating tokens from words when the prompt is code or JSON.
2. Burying the best evidence in the middle of a long prompt, and then blaming the search.
3. Filling a large window because it is there.
4. Reading a large attention weight as importance.
5. Putting a clock or a request id in front of the stable prefix.
6. Taking a needle score for a measure of reasoning.

---

## Further reading

- Liu, N. F. *et al.*, *["Lost in the Middle: How Language Models Use Long Contexts"](https://arxiv.org/abs/2307.03172)* (arXiv 2023, TACL 2024): Section 5; Tables 1, 3 and 6 hold its numbers.
- Xiao, G. *et al.*, *["Efficient Streaming Language Models with Attention Sinks"](https://arxiv.org/abs/2309.17453)* (2023).
- Su, J. *et al.*, *["RoFormer: Enhanced Transformer with Rotary Position Embedding"](https://arxiv.org/abs/2104.09864)* (2021).
- Press, O. *et al.*, *["Train Short, Test Long: Attention with Linear Biases Enables Input Length Extrapolation"](https://arxiv.org/abs/2108.12409)* (2022).
- Sennrich, R. *et al.*, *["Neural Machine Translation of Rare Words with Subword Units"](https://arxiv.org/abs/1508.07909)* (2016).
- OpenAI, *["Tokenizer"](https://platform.openai.com/tokenizer)* and the [`tiktoken`](https://github.com/openai/tiktoken) library.
- Anthropic, *["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)* documentation (consulted 23 December 2026): the rules of Section 7.
- Kamradt, G., *["Needle In A Haystack: Pressure Testing LLMs"](https://github.com/gkamradt/LLMTest_NeedleInAHaystack)* (2023).
- Hsieh, C.-P. *et al.*, *["RULER: What's the Real Context Size of Your Long-Context Language Models?"](https://arxiv.org/abs/2404.06654)* (2024).
- Hong, K. *et al.*, *["Context Rot: How Increasing Input Tokens Impacts LLM Performance"](https://www.trychroma.com/research/context-rot)* (Chroma, 2025).

---

## What to read next

- **[Post 04 - Tokens, windows, and budgets](ctx-004):** turns tokens into a budget that you can estimate before a call is made.
- **[Post 25 - Long context vs. RAG: a decision framework](ctx-025):** when to load a whole corpus, and when to retrieve.
