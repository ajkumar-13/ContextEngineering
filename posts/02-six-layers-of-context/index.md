# 02 - The six layers of context

> **TL;DR.** Somebody types one short sentence to an application built on a large language model (LLM), and the model reads thousands of words before it answers. In this post we open such a request and sort it into six layers, each with its own job and lifetime. The layers explain why a request is ordered as it is. They also tell you where to look when an answer is wrong, though a complaint does not always point at the layer that failed.

![Six horizontal bands stacked from the top, 01 System prompt, 02 Tools and MCP descriptions, 03 Memory and state, 04 Retrieved chunks, 05 Conversation history and 06 User instruction, each with a one-clause job, bracketed on the right by lifetime: stable prefix, per-turn injection, growing tail and trigger.](diagrams/01-six-layer-stack.svg)

*What the model reads on one call. The colour shows how long a layer lives. MCP, the Model Context Protocol, is a standard way to connect tools.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **The model starts from nothing on every call.** What your application knows about this user and this task has to be in the request, as one flat sequence of tokens.
- **Six layers fill that sequence.** They are the system prompt, tools and MCP descriptions, memory and state, retrieved chunks, conversation history, and the user instruction.
- **Their lifetimes differ.** Layers 01 and 02 stay the same, 03 and 04 are assembled for the turn, 05 grows, and 06 is new.
- **Stable layers go first, because a prompt cache reuses only an identical beginning.** On Claude Sonnet 5.6, reading that beginning from the cache costs a twentieth of the normal price.
- **The question goes last.** It changes every time, and Anthropic reports better answers in tests with the question at the end.
- **A role is not a layer.** In our example request, four messages have the role `user`, and the user typed two of them.
- **A symptom tells you where to look first.** Only the request that was really sent tells you whether you are right.

**Have ten minutes?** Read [Section 10](#10-the-six-layers-in-a-real-api-call) for a real request, [Section 11](#11-why-the-order-matters) for the order, and [the case file](#case-file-the-box-office) to find a fault that hides behind another.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 01 - Why context engineering, and why now](ctx-001).
>
> **Safe to skip?** You can skip this post if you can split a raw request body into the six layers by eye, and say why the stable layers go first.
>
> **After reading, you will be able to:**
>
> - Name the six layers of a context window in their fixed order and state the job and the lifetime of each.
> - Identify every layer in a raw Anthropic, OpenAI, or Gemini request body.
> - Explain why the stable layers are sent first and the user instruction last, in terms of prompt caching and position.
> - Predict which layer is most likely at fault for a reported symptom, and say what to inspect in it.

---

## 1. The question: what does the model literally receive?

A theatre has an assistant for its box office. On Monday evening a patron writes: "I have two seats for Friday." The assistant is delighted to hear it. A minute later the patron adds: "Can you make it three?"

What is "it"? The model does not remember, because it keeps nothing from the first call. The application sends the earlier messages again, and the model reads them as if for the first time.

> **Predict first.** Some providers offer to store the chat for you. The second call then sends only "Can you make it three?" and a reference to the stored messages. What are you billed for as input?
>
> - **A.** Only the new message, because the provider already has the others
> - **B.** The new message and the stored ones
> - **C.** The new message, and a small fee for the storage

<details>
<summary>Check your prediction</summary>

**B.** Storage saves you the sending, and not the reading. The model still has to read the whole chat to know what "it" is, and OpenAI, for example, [bills the earlier messages as input](https://developers.openai.com/api/docs/guides/conversation-state) each time.

</details>

So the model has no memory of the last conversation, and it consults no database behind your back. On each call it receives **one flat sequence of tokens**, the word pieces that it reads and writes, and produces the next token. Whatever the application "knows" has to be written into that sequence, every time.

Flat does not mean shapeless. The sequence is assembled from a handful of recurring parts, each written by a different piece of code. This series sorts them into six layers. Why is that worth the trouble?

---

## 2. Why "layers"?

The word is borrowed from networking and graphics, for the same reason: it lets you think about one concern at a time. Each layer has

- a **purpose**: the question it answers for the model,
- a **lifetime**: how often it changes,
- a **cost shape**: how it interacts with the **prompt cache**, a provider's store for the repeated beginning of a request,
- and a **failure mode**: the kind of bug it causes when it goes wrong.

These four differ from layer to layer. So do not debug by squinting at the raw prompt. Ask *"which layer is wrong?"*

> **Good to know.** There is nothing magical about the number six. Anthropic's [article on context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) discusses system prompts, tools, examples and message history. IBM Think lists the system prompt, the user's query, retrieved documents, structured data, the interaction history and tool outputs. Both map onto our six with small changes.

---

## 3. The six layers, briefly

The numbers and the order stay the same throughout the series. The sizes are illustrative orders of magnitude.

| # | Layer | Purpose | Lifetime | Tokens (illustrative) |
|---|-------|---------|----------|--------------|
| 01 | **System prompt** | Identity, rules, format, knowledge the model always needs | rarely changes | 500 to 10,000 |
| 02 | **Tools and MCP descriptions** | The schema of every callable function | rarely changes | 1,000 to 20,000 |
| 03 | **Memory and state** | Persistent facts about the user, the session or the task | the store changes between sessions; what is sent is chosen per call | 100 to 5,000 |
| 04 | **Retrieved chunks** | Evidence retrieved for *this* turn | changes every turn | 1,000 to 50,000 |
| 05 | **Conversation history** | Earlier turns of the session, with every tool call and its result | grows every turn | 0 to 100,000 |
| 06 | **User instruction** | What the user just asked | new every turn | 10 to 1,000 |

The lifetimes fall into four classes. Layers 01 and 02 are the **stable prefix**, identical from call to call. Layers 03 and 04 are the **per-turn injection**, layer 05 is the **growing tail**, and layer 06 is the **trigger**: small, last, and the reason all the others exist.

---

## 4. Layer 01: System prompt

The system prompt tells the model who it is, how to behave, what format to answer in, and what to take as known. It typically covers five blocks:

1. **Identity**: "You are a senior backend engineer working in this monorepo."
2. **Rules**: "Never run `rm -rf` without explicit confirmation. Always run the test suite after edits."
3. **Format**: "Answer in Markdown. Use fenced code blocks. Cite file paths as `src/foo.py:42`."
4. **Knowledge**: short, stable facts, such as the project's stack, the team's conventions and the build command.
5. **Tool-use guidance**: when to reach for which tool. The schemas themselves are layer 02.

In well-run projects this text is **software**, with versions and reviews.

> **Find the mistake.** The theatre's system prompt reads:
>
> ```text
> You are the box-office assistant of our theatre.
> Answer in two sentences. Never promise a refund.
> The patron is Mira, a member since 2019.
> It is 18:42.
> Programme notes for tonight: [2,000 words]
> ```
>
> Its author says: "The model needs all of this to answer Mira, so all of it belongs in the system prompt."

<details>
<summary>Show the mistake</summary>

**"Needed for this answer" is not "the same for every answer".** Only the first two lines hold for every patron on every day. Mira's details vary between patrons, so they belong in layer 03. The time changes by the minute, so it goes with the material of the turn, in layer 03 or 06. The programme notes are large, and few questions need them, so they are fetched on demand, as layer 04.

</details>

So three things do *not* belong here: anything that changes per turn (layer 03, 04 or 06), anything large (layer 04), and anything that varies between users of the same application (layer 03).

> **Good to know.** Coding agents keep such instructions in Markdown files: `CLAUDE.md` for Claude Code, and [`AGENTS.md`](https://agents.md/), which Codex, Cursor and others read, and Claude Code too if there is no `CLAUDE.md`. They do the job of layer 01, but the host decides where the text goes. [Claude Code's documentation](https://code.claude.com/docs/en/memory) says that `CLAUDE.md` arrives as "a user message after the system prompt". [Post 14](ctx-014) covers both files.

---

## 5. Layer 02: Tools and MCP descriptions

The box-office assistant can also do things, such as find free seats. For that, the model has to see each function that it may call: its name, description and parameters, written in JavaScript Object Notation (JSON). From these it decides whether to call a tool, and which one.

**Tool schemas are a token bill.** Ten tools of 400 tokens each (illustrative) occupy 4,000 tokens on every call, before the user has typed anything. Providers can load large tool sets on demand instead, which [post 15](ctx-015) covers together with the question of how many tools is too many.

> **Watch out.** A tool description looks like documentation, and it is easy to be lazy about. It is prompt text. If it is vague, the model has little to choose by.

Many tools arrive through the **Model Context Protocol (MCP)**, the open protocol that connects a host application (Claude Desktop, Cursor, VS Code, or your own) to external servers. A server offers **tools** (functions the model can call), **resources** (data the application can read) and **prompts** (reusable templates). The host passes the names, descriptions and input schemas of the server's tools to the model, as part of layer 02 like any other tool.

---

## 6. Layer 03: Memory and state

Whatever should outlive a single call, and is not literally part of the conversation, lives here:

- **Short-term memory**: scratchpads and plan files for the current task.
- **Long-term memory**, in three kinds:
  - **Episodic**: past interactions ("on 4 April the patron asked about parking"), stored as events and retrieved by similarity.
  - **Semantic**: distilled facts and preferences ("prefers matinees, sits near the aisle"), curated and slowly changing.
  - **Procedural**: rules and how-tos learned about one user or account. Team rules live in `AGENTS.md`, and packaged skills in a `SKILL.md` ([post 16](ctx-016), Section 6).

Whatever the store, what reaches the model is text in the request. A common pattern replays the selected memories as a synthetic exchange at the start of the message list: the application writes a user message with the stored facts, and a short assistant reply that acknowledges them. Others put the facts in the first user message, or in a block after the cached part of the system prompt. They are layer 03 there too: the job decides, not the field.

> **Watch out.** Saving a memory is only half of the job. When the assistant "forgets", check both halves: was the fact written, and was it sent?

---

## 7. Layer 04: Retrieved chunks

Layer 04 answers the question *"what evidence does the model need for this specific question?"* Fetching relevant text at query time and pasting it into the prompt is called **retrieval-augmented generation (RAG)**. The basic pipeline has four steps:

1. **Index**: split the documents into chunks, embed each chunk (turn it into a vector that captures its meaning), and store the vectors.
2. **Retrieve**: embed the user's question and find the candidate chunks with the most similar vectors. Adding a classic keyword score, BM25 (Best Matching 25), makes it *hybrid search*.
3. **Rerank**: a cross-encoder, a model that reads the question and a chunk together, scores the candidates again.
4. **Pack**: join the best few chunks into an evidence block in the prompt.

[Post 09](ctx-009) defines these terms properly. The pipeline is the floor, not the ceiling. [Contextual retrieval](https://www.anthropic.com/news/contextual-retrieval) (Anthropic, September 2024), agentic retrieval (the model searches with a tool, so its finds arrive in layer 05), GraphRAG and Self-RAG build on it. See [post 11](ctx-011) and [post 17](ctx-017).

> **Watch out.** Do not paste memories and fresh evidence into one block. Memory is what the application has recorded about this user or task. Chunks come from documents that exist without them. If they are mixed, you can no longer tell whether a stale memory or a bad chunk caused a wrong answer.

---

## 8. Layer 05: Conversation history

This is what most people think of as "the chat", and it is sent again on every call. What does that add up to?

> **Predict first.** A patron chats with the assistant for 20 turns, with one call per turn. Each question and its answer together take 300 tokens (illustrative), and nothing is trimmed. How many tokens of history has the application sent by the end?
>
> - **A.** About 6,000, which is 20 times 300
> - **B.** About 12,000, because each turn is sent once and then once more
> - **C.** About 57,000

<details>
<summary>Check your prediction</summary>

**C.** The first call carries no history, the second 300 tokens, the third 600, and the twentieth 5,700. Together that is $300 \times (0 + 1 + \dots + 19) = 300 \times 190 = 57{,}000$. Answer A is the length of the transcript. The first exchange alone was sent 19 times.

</details>

If you double the number of turns, you send about four times as much history. In a long session layer 05 can become the largest layer, and it is usually the first to run out of room. If nobody trims it, the cost per call climbs turn after turn, until the provider rejects a request that no longer fits the window. Three strategies are common:

- **Sliding window**: keep the last N turns and drop the rest. Cheap and simple, and everything older is lost.
- **Rolling summary**: keep a summary of the older turns and the recent ones verbatim. The `/compact` command of Claude Code is a relative: the model summarises the message history, and the session continues from the summary.
- **Selective recall**: embed the conversation and retrieve only the turns that matter for the current question. More work, often worth it.

There is a fourth: **keep no history at all.** For a one-shot translation or a fresh code review, starting clean is often both the cheapest and the best choice. [Post 12](ctx-012) treats all of these as compression.

---

## 9. Layer 06: The user instruction

The thing the user typed. Three properties matter:

1. **It is small.** Usually a sentence or two.
2. **It is placed last,** for two reasons that Section 11 explains.
3. **It is usually the only layer the user thinks about.** The rest is invisible, which is why good context engineering looks, to users, as if the model "just got better".

So bug reports can mislead. People describe a problem in the language of layer 06, "I asked for X and got Y", even when the fault lies in layers 01 to 05. To find it, we have to look at the request itself.

---

## 10. The six layers, in a real API call

An application talks to the model through the provider's application programming interface (API), and each call has a request body. [`context_inspector.py`](codebox) assembles one in the shape of Anthropic's Messages API. This is its core, where `add` appends one message and notes its layer:

```python
    # Layer 03: memory replayed as a synthetic exchange
    if memory:
        notes = "\n".join(memory)
        add({"role": "user", "content": f"<memory>{notes}</memory>"}, 3)
        add({"role": "assistant", "content": "Acknowledged."}, 3)

    # Layer 04: retrieved chunks as a user-side evidence block
    if retrieved_chunks:
        evidence = "\n".join(f"<chunk>{c}</chunk>" for c in retrieved_chunks)
        add({"role": "user", "content": evidence}, 4)

    # Layer 05: the prior turns of this session
    for turn in history:
        add(turn, 5)

    # Layer 06: the current user turn, placed last
    add({"role": "user", "content": user_instruction}, 6)
```

> **Predict first.** We call it with one tool, one memory, one chunk, one earlier question with its answer, and a new question. The `messages` list then has six entries. How many of them did the user type?
>
> - **A.** Two
> - **B.** Three
> - **C.** Four, the ones with the role `user`

<details>
<summary>Check your prediction</summary>

**A.** The user typed the earlier question and the new one. Four entries do have the role `user`, but the application wrote two of them: the memory and the chunk. It also wrote the assistant's "Acknowledged.", which no model ever said. The role tells you how the message is presented to the model, and not where it came from.

</details>

![The JSON request body that the script prints, with each entry bracketed to its layer: the system field is 01, the one tool object 02, the memory message and its acknowledgement 03, the chunk message 04, the earlier question and answer 05, and the last user message 06; model and max_tokens are call settings, not a layer.](diagrams/02-request-xray.svg)

*Layers 01 and 02 have fields of their own, and layers 03 to 06 share the messages list. The last two fields are settings of the call and belong to no layer.*

<details>
<summary>Show the layer map that the script prints</summary>

```text
layer map:
  system       01 System prompt
  tools[0]     02 Tools and MCP descriptions
  messages[0]  03 Memory and state
  messages[1]  03 Memory and state
  messages[2]  04 Retrieved chunks
  messages[3]  05 Conversation history
  messages[4]  05 Conversation history
  messages[5]  06 User instruction
```

</details>

> **Tip.** Print the assembled body of your own application, and label every part. What looks like a failure of the model can turn out to be a stale memory or a wrong chunk, in plain sight.

The same six jobs appear in OpenAI's and Google's APIs, whose reference pages we consulted on 23 December 2026. Only the field names differ:

| Layer | Anthropic Messages | OpenAI Chat Completions | OpenAI Responses | Gemini `generateContent` |
|---|---|---|---|---|
| 01 | `system` | first entry in `messages`, role `system` or `developer` | `instructions`, or a `developer` or `system` item in `input` | `systemInstruction` |
| 02 | `tools` | `tools` | `tools` | `tools` (`functionDeclarations`) |
| 03 to 05 | entries in `messages` | entries in `messages` | items in `input` | entries in `contents` |
| 06 | last `user` message | last `user` message | last `user` item in `input` | last `user` entry in `contents` |

*Gemini calls the assistant's role `model`.*

> **Good to know.** Tool results belong to layer 05. Within the current turn they come after the user's message, and on Anthropic they have the role `user` too. So in an agent, layer 06 is not always last, and the last `user` message is not always the user's.

---

## 11. Why the order matters

The API would accept other orders. Three things speak for the stable layers first and the question last.

### Caching

A prompt cache reuses only an identical beginning, the **prefix**. According to Anthropic's ["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) documentation, consulted on 23 December 2026, a hit needs segments that are 100 percent identical, up to and including the block marked for caching. Reading from the cache then costs 0.05 times the input price on Claude Opus 5.6 and Claude Sonnet 5.6, and 0.1 times on Claude Haiku 5.5 and most other Claude models. Writing to it costs more than normal input: 1.25 times, for an entry that lives five minutes.

> **Predict first.** Our patron asks a new question. The system prompt and the tools are the same as a minute ago. The application fetches new chunks. The earlier turns of the chat have not changed by a letter. What can this call read from the cache?
>
> - **A.** Layers 01 and 02 and the earlier turns, everything that has not changed
> - **B.** Layers 01 and 02 only
> - **C.** Nothing, because the request as a whole is different

<details>
<summary>Check your prediction</summary>

**B.** The earlier turns are unchanged, but they stand behind the new chunks. A cache does not skip a changed part and resume after it. The identical beginning ends where the first difference stands, and that is in layer 03 or 04.

</details>

The middle of our order is a compromise. History placed before the chunks could be cached too, and some applications send it that way. Layers 01 and 02 always go to the front, where later calls can reuse them. Two conditions apply: the prefix has to reach the provider's minimum length, and the calls have to come within the cache's lifetime.

![Two calls, one turn apart, drawn as strips of the six layers. With stable layers first, 01 and 02 are equal and read from the cache, while 03 to 06 differ and are billed at the full input rate. With a new request id in the system prompt, 01 already differs and nothing is read from the cache.](diagrams/03-prefix-cache.svg)

*One innocent-looking line in the system prompt, and the cached prefix is gone.*

The figure uses the layer order 01 to 06. Anthropic builds its prefix in the order `tools`, `system`, `messages`, so there layer 02 comes before layer 01. A changed system prompt then still leaves the tool list reusable, if a cache marker stands at its end. [Post 05](ctx-005) works out the costs.

> **Watch out.** A broken cache does not show in the answers. It shows in the usage block of the response, where the number of tokens read from the cache (`cache_read_input_tokens` on Anthropic) stays low. Look for a request id, a clock or a user's name in the system prompt, and for a tool list that differs between calls. Each change means paying for a new write.

### Position

Liu et al. (["Lost in the Middle"](https://arxiv.org/abs/2307.03172), 2023) moved the relevant information through a long input and measured how well language models used it, in question answering over many documents and in key-value retrieval. Accuracy was often highest with it at the start or the end, and dropped significantly with it in the middle.

That study moved the evidence. For the question, Anthropic's [prompting guide](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) reports up to 30 percent better answers in tests with it at the end. Background that the model should have read, but need not dwell on, can sit in the middle. If you put the question first and thirty chunks after it, the model may summarise the chunks and never answer. [Post 03](ctx-003) shows the measured curve.

### Failure isolation

If each layer is always in the same place, you can inspect a misbehaving application one layer at a time. Which layer do you open first?

---

## 12. A pragmatic mental model

The symptom that a user reports often points at a layer. The table is a starting heuristic, not a law, and some bugs span layers.

| Symptom the user reports | Most likely layer | Look at | Treated in |
|---|---|---|---|
| "It ignored an instruction it followed yesterday." | 01 System prompt | A rule was edited, truncated, or buried mid-prompt | [post 14](ctx-014) |
| "It calls the wrong tool or invents parameters." | 02 Tools and MCP descriptions | Vague names or descriptions; too many tools competing | [post 15](ctx-015) |
| "It forgot a preference I set earlier." | 03 Memory and state | Nothing was saved, or the memory was not replayed | [post 16](ctx-016) |
| "The answer is confidently wrong on a fact in our docs." | 04 Retrieved chunks | The right chunk was never retrieved, or was reranked out | [post 11](ctx-011) |
| "It loses the thread in long chats." | 05 Conversation history | The window overflowed, or the key turn fell out of the summary | [post 12](ctx-012) |
| "It answers a different question than I asked." | 06 User instruction | The request is buried above other content, not placed last | [post 06](ctx-006) |

If the first guess turns out wrong, use the layers as a checklist. Walk them from 01 to 06 and ask of each: *"is this layer carrying what it should, and nothing it should not?"* The failures themselves (distraction, confusion, conflict, lost-in-the-middle, tool-storm) get their own treatment in [post 06](ctx-006).

---

## Case file: the box office

You look after the assistant of our invented theatre. It runs on Claude Sonnet 5.6, and it keeps the last five turns of a chat. On your desk lie two complaints and a proposal.

A patron who uses a wheelchair writes: "I told your assistant last season that I need step-free seats. Yesterday it offered me row K, up three steps." The box office has already called and found better seats. You open yesterday's request:

```text
01  (the usual rules of the box office)
02  find_seats(date, count)
    "Find free seats."
03  This patron needs step-free seats.
04  Programme notes, The Winter's Tale
05  (empty)
06  Two seats for Saturday, please.
```

The tool had answered with seat numbers and prices, and the model offered the first ones.

> **Case question 1.** Which layer do you repair?
>
> - **A.** Layer 03, because the assistant forgot a preference
> - **B.** Layer 02, because the tool says nothing about steps
> - **C.** Layer 01, with a rule to respect access needs

<details>
<summary>Check your answer</summary>

**B.** The complaint sounds like the third row of the table, but the memory was saved and it was sent. What the model lacked was a way to act on it. The tool has no parameter for step-free seats, and neither its description nor its answer mentions steps. A rule in layer 01 could make the assistant admit that it does not know. It could not tell it which rows have steps.

</details>

> **Case question 2.** The front-of-house manager proposes a first line for the system prompt: "Patron: {name}. Curtain up in {minutes} minutes." The system prompt and the tools are cached, with one marker after both. What do you do with the line?
>
> - **A.** Send it in layer 03, after the cached part.
> - **B.** Accept it. One short line hardly changes the bill.
> - **C.** Accept it as the last line of the system prompt, so that the rules before it stay cached.

<details>
<summary>Check your answer</summary>

**A.** The line is short, but it makes the prefix different for each patron and each minute. Then calls that could have read the prefix at 0.05 times the input price write it at 1.25 times, so they pay 25 times as much for the prefix. C sounds clever, but the only marker stands after the line, so the marked part still changes. In layer 03 the model reads the same words, and the prefix stays intact.

</details>

> **Case question 3.** In the first turn of a chat, a patron mentioned that one of the party uses a hearing loop. In turn nine the assistant offered seats outside the loop. What do you change?
>
> - **A.** Tell the model in the system prompt to read the whole chat carefully.
> - **B.** Keep the last eight turns and not five.
> - **C.** Save such a need to layer 03 when it is mentioned, and send it from there.

<details>
<summary>Check your answer</summary>

**C.** With a window of five turns, turn one was no longer in the request, so careful reading cannot find it. Eight turns would have rescued turn nine, and failed in turn ten. An access need should outlive the window, and that is what layer 03 is for.

</details>

<details>
<summary>Close the case</summary>

Give `find_seats` a step-free option and let its answer name the steps. Put the patron's name and the minutes in layer 03. Save access needs there too, but ask the patron first, because this is personal information. Then print the request for each of the three situations again. Two complaints sounded like forgetting, and only one of them was.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Putting data that changes, such as a clock or a name, into the system prompt.
2. Treating tool schemas as free. As an illustrative rule of thumb, a tool that is not worth 200 tokens on every turn should not be a tool.
3. Mixing memory and retrieval in one block.
4. Placing the question before the evidence.
5. Repairing the layer that the complaint names, without opening the request.

---

## Further reading

- Anthropic Engineering, *["Effective context engineering for AI agents"](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)* (September 2025): the components of context, and compaction in Claude Code.
- Anthropic, *["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)* documentation: the identical-prefix rule, the cache order and the price of a read.
- Anthropic, *["Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval)* (September 2024): the technique named in Section 7.
- IBM Think, *["What is context engineering?"](https://www.ibm.com/think/topics/context-engineering)*: another list of the parts of a context.
- Liu, N. F. *et al.*, *["Lost in the Middle: How Language Models Use Long Contexts"](https://arxiv.org/abs/2307.03172)* (arXiv 2023, TACL 2024): the position result of Section 11.
- OpenAI, [API reference for Chat Completions and Responses](https://developers.openai.com/api/reference/), and Google, Gemini API reference, [`generateContent`](https://aistudio.google.com/api-reference/generate-content): the field names in Section 10.

---

## What to read next

- **[Post 03 - How LLMs actually read context](ctx-003):** the tokens, attention, positions and caching behind the order of these layers.
- **[Post 06 - Five context failure modes](ctx-006):** turns the symptom table of Section 12 into five named failures, each with a first fix.
