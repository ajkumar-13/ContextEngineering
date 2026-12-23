# 01 - Why context engineering, and why now

> **TL;DR.** A large language model (LLM), the kind of program behind today's chatbots, can give a wrong answer to a perfectly good question. Often the cause is neither the question nor the model, but what else the model was given to read. **Context engineering** is the work of choosing that material well. This post shows why the work got a new name in 2025, what is new about it, and what to repair when an answer is wrong.

![Left, 2022: one box, 06 user instruction, is all of the work. Right, 2025: six bands from 01 system prompt to 06 user instruction. Tools, memory and retrieval added layers 02, 03 and 04; 01 and 05 were already there.](diagrams/01-from-message-to-window.svg)

*The user's sentence is still there, as one layer of six. Section 1 explains the others.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **The work outgrew its name.** Prompt engineering shapes one message. Context engineering assembles everything that a model reads on a call, and the user's message is one layer of six.
- **Three changes did it.** Models gained tools, access to outside data, and memory. Each adds text to the request that the user never typed.
- **The techniques are mostly old.** New are the layered request and the budget: 100,000 input tokens on Claude Sonnet 5.6 cost 0.20 dollars, on every call at the full price.
- **There are five jobs.** Decide what goes in, what stays out, where each piece sits, when to refresh, and how to measure the result.
- **Check the window first, then the wording, then the model.** No rewording and no stronger model can supply a fact that was never sent.

**Have ten minutes?** Read [Section 1](#1-the-question-why-did-prompt-engineering-stop-describing-the-work) for the six layers, [Section 5](#5-when-is-a-problem-not-a-context-problem) for the test that sorts problems, and [the case file](#case-file-the-enquiry-desk) to try it.

</details>

> **Before you start.**
>
> **Prerequisites:** none. If you have chatted with a model, you know enough.
>
> **Safe to skip?** Yes, if you can say how context engineering differs from prompt engineering, name its five jobs, and sort a failing LLM feature into a prompt, context or model problem.
>
> **After reading, you will be able to:**
>
> - State in one sentence what separates context engineering from prompt engineering.
> - Recognise the five recurring jobs of a context engineer in a description of an LLM feature.
> - Decide whether a given problem is a prompt problem, a context problem, or a model problem.
> - Price one uncached call from its input tokens and a per-million-token input rate.

---

## 1. The question: why did "prompt engineering" stop describing the work?

Imagine a public library with an assistant at its enquiry desk. A visitor types: "Can I renew the novel I have at home?" Yes, says the assistant, for three more weeks. Three weeks later the visitor is back with a fine. Somebody had reserved the book, and this library does not renew reserved books.

The staff check what the model had been sent: its instructions, the renewal rules, and the question. The reservation was in the loan system, and not in the request.

> **Predict first.** The staff add a line to the assistant's instructions: "Check whether the book is reserved before you answer." They change nothing else. What happens next time?
>
> - **A.** The assistant gets it right, because it now knows what to look for.
> - **B.** The assistant still cannot tell. At best, it says so.
> - **C.** The assistant looks the book up in the loan system.

<details>
<summary>Check your prediction</summary>

**B.** The new line tells the model what matters, and the fact itself is still missing. The model can only work with what it learned in training and what stands in the request, and this reservation is in neither. C would need a connection to the loan system, and nobody has built one. A better instruction may turn a wrong answer into an honest "I cannot see that", which is progress, but the visitor still does not know.

</details>

The staff did what had worked in December 2022, when "prompt engineering" was an accurate name. A user typed one message, the **prompt**, into a chat box. If the answer was bad, the user reworded it. The whole practice fitted in that box.

By 2025, three changes had broken the name. Each added text to the request that the user never typed.

**First, models gained tools.** A **tool** is a function that the model can ask the application to run, such as a loan search. OpenAI added function calling to its application programming interface (API), through which programs talk to the model, in June 2023 (["Function calling and other API updates"](https://openai.com/index/function-calling-and-other-api-updates/)). Google's Gemini followed in [December 2023](https://blog.google/technology/ai/gemini-api-developers-cloud/). In November 2024, Anthropic introduced the Model Context Protocol (MCP) ([post 15](ctx-015)), an open standard for exposing tools and data to models, which made tool definitions portable across applications.

By default, on every **call**, one request and its answer, the model reads the definition of each tool it might use, in the data format JSON (JavaScript Object Notation). A large catalogue can fill thousands of tokens (an illustrative size). **Tokens** are the word pieces that a model reads and writes.

**Second, models gained access to outside data.** In **retrieval-augmented generation (RAG)**, named by Lewis et al. in 2020, the system searches a document collection and places a few relevant passages, called **chunks**, in the request. The user asks one line, and the model reads pages of evidence.

**Third, models gained memory.** Many **agents**, systems in which the model works through a task step by step, keep records of past sessions, facts in a project file, and reusable instructions.

Two parts existed already: the **system prompt**, the application's standing instructions, and the conversation so far, sent again with each new message. With the user's own message, that makes six layers:

| Layer | At a well-equipped library desk |
|---|---|
| 01 System prompt | "You help our visitors." |
| 02 Tools and MCP descriptions | how to look up a loan |
| 03 Memory and state | this visitor prefers large print |
| 04 Retrieved chunks | the renewal rules |
| 05 Conversation history | what was just said |
| 06 User instruction | "Can I renew the novel?" |

All that the model reads on a call is its **context**, and the space for it and the answer is the **context window**. Prompt engineering shapes one message. Context engineering assembles the whole window.

> **Watch out.** Context engineering is not another word for RAG. Retrieval fills layer 04, one of six. Tune only your document search, and a missing tool or a stale memory can still let you down.

---

## 2. Who said what, and when

The work changed before the name did. Function calling shipped two years before "context engineering" became the common term. Then, within a few months of 2025, several writers spread it.

![A timeline from 2020 to 2026. Below the axis: the RAG paper, 2020; OpenAI function calling, June 2023; Model Context Protocol, November 2024. Above it: Martin's essay and Karpathy's post, June 2025; Anthropic Engineering's article, September 2025.](diagrams/02-timeline.svg)

*Below the axis, the work changes. Above it, the name arrives.*

**Andrej Karpathy** helped to popularise the term in a [post on X on 25 June 2025](https://x.com/karpathy/status/1937902205765607626), responding to Shopify's chief executive Tobi Lütke. It holds a much-quoted definition:

*"+1 for 'context engineering' over 'prompt engineering'. People associate prompts with short task descriptions you'd give an LLM in your day-to-day use. When in every industrial-strength LLM app, context engineering is the delicate art and science of filling the context window with just the right information for the next step."*

Four more point the same way:

- **Lance Martin** published ["Context Engineering for Agents"](https://rlancemartin.github.io/2025/06/23/context_engineering/) on a personal blog in June 2025. The LangChain blog ran a version in July. Its four buckets of strategies organise this series: **write, select, compress, isolate** (WSCI).
- **Anthropic Engineering** published ["Effective context engineering for AI agents"](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) in September 2025. It calls the work "the natural progression of prompt engineering" and context "a finite resource with diminishing marginal returns". The aim is "the smallest possible set of high-signal tokens" that makes the desired result most likely.
- **Dex Horthy's** ["12-Factor Agents"](https://github.com/humanlayer/12-factor-agents) (2025) draws on conversations with founders. Many products sold as AI agents, it says, are "mostly deterministic code", ordinary programs, with model calls at chosen points. One factor is "Own your context window".
- **IBM Think** defines the term in ["What is context engineering?"](https://www.ibm.com/think/topics/context-engineering) (page dated 28 April 2026) as "the practice of deliberately designing, structuring and optimizing the context provided to a large language model (LLM) to produce more accurate, relevant and reliable outputs".

---

## 3. What is genuinely new, and what is not

Is the new name just hype? Most techniques are old: worked examples, system prompts, retrieval and summaries were all in use before 2025. But two large things did change.

**The request is no longer a single string.** A modern API call is a structured object: a system prompt, a list of tool definitions and a list of messages, often with retrieved documents.

**The window is finite, and filling it costs money.** The three Claude models in this series have a window of a million tokens, about 555,000 words, according to Anthropic's ["Models overview"](https://platform.claude.com/docs/en/models/overview). That sounds endless until tools, documents and history fill it.

> **Good to know.** The window is a hard limit that comes with the model. The context is what you choose to put in it. One is the budget, the other the spending plan.

Anthropic's ["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing) page, consulted on 23 December 2026, lists input for Claude Sonnet 5.6 at 2 US dollars per million tokens. **Input** is everything we send. A call with 100,000 input tokens therefore costs

$100{,}000 \times 2 / 1{,}000{,}000 = 0.20$ dollars,

twenty cents before the model has written a word. (This is the uncached price: providers can store a repeated beginning and charge less for it.) Ten thousand such calls a day, an illustrative workload, cost 2,000 dollars in input alone.

> **Predict first.** Your system prompt holds 1,000 tokens that nobody needs, about a page of text. You make 10,000 uncached calls a day on Claude Sonnet 5.6. What does that page cost in a year?
>
> - **A.** About 20 dollars
> - **B.** About 700 dollars
> - **C.** About 7,300 dollars

<details>
<summary>Check your prediction</summary>

**C.** On one call, the page costs $1{,}000 \times 2 / 1{,}000{,}000 = 0.002$ dollars, a fifth of a cent. Ten thousand calls make that 20 dollars a day, and 365 days make it 7,300. Answer A is the price of a single day. The model reads that page again on every call, and you pay for each reading.

</details>

So each choice shows up in money, and in waiting time too. [Post 04](ctx-004) sizes a call on an envelope, and [post 05](ctx-005) prices it in full, caching included.

> **Watch out.** Price only the user's sentence, without the tools, chunks and history, and the bill can be many times your estimate. Prices also change, so write the date beside each one.

In short, context engineering is the same craft as prompt engineering, applied to a larger surface, under hard budgets.

---

## 4. The five jobs of a context engineer

Coding agent, support bot or research assistant, the work has the same five jobs.

![The six layers go as one stack into a model and on to an answer. Tool schemas, memories and documents enter layers 02 to 04; an unused tool and a stale chunk stay out. The order of the stack, layer 05 and the answer carry jobs 3, 4 and 5.](diagrams/03-five-jobs.svg)

*Each job, placed where it acts on the window.*

**1. Decide what goes in.** Which layers do we fill, with which tools, memories and documents? It is the most visible job, and often the first. Our library failed here.

**2. Decide what stays out.** This is the harder and more important sibling. Every token that does not need to be in the window competes with the tokens that do. So pruning is correctness work, and [post 06](ctx-006) shows the failures that follow when it is skipped.

> **Watch out.** When an answer is bad, the reflex is to add something. More tokens are not more signal, and sometimes the repair is to remove some. The layers also share one budget: what you add to one leaves less for the others.

**3. Decide where each piece sits.** Does order matter, if the model reads everything?

> **Predict first.** In a 2023 study, a long request held many documents and a question. One document had the answer. Where did the models use it least reliably?
>
> - **A.** In the middle of the documents
> - **B.** At the start, because it is the furthest from the question
> - **C.** Nowhere in particular, because a model reads every token

<details>
<summary>Check your prediction</summary>

**A.** Liu et al. (["Lost in the Middle"](https://arxiv.org/abs/2307.03172), 2023) measured this on the models of their time. Those models used a relevant passage more reliably at the start or the end of a long input than in the middle. Reading every token is not the same as using every token equally well.

</details>

[Post 03](ctx-003) shows the measurement. Order matters for the price too: caches match the beginning of a request, its **prefix**, so the layers to be cached go first ([post 05](ctx-005)). This series puts the user instruction last, on purpose ([post 02](ctx-002)).

**4. Decide when to refresh, compress, or write out.** A long session piles up stale and repeated tokens, and the answers can suffer. So we plan when to summarise the history, or move notes into files or a memory store ([post 08](ctx-008), [post 12](ctx-012) and [post 16](ctx-016)).

**5. Decide how to measure whether it worked.** Without records of calls, a fixed set of test questions and a view of the costs, every change is a guess. What improves some answers can quietly spoil others ([post 20](ctx-020) and [post 22](ctx-022)).

> **Tip.** Do not ship a change because a handful of answers look better. Collect real questions with known right answers, and let that set decide.

If you do any of these jobs, you are doing context engineering, whatever your title says.

---

## 5. When is a problem not a context problem?

Before you build a document search or a memory, rule out two simpler possibilities. Two questions do it, and their order matters.

![A decision chart. Is the right information in the window, in a sensible place and amount, with no contradiction? No: context problem. Yes: does rewording the instruction fix the answer? Yes: prompt problem. No: model problem.](diagrams/04-which-problem.svg)

*Rewording can only help with information that is there, so the window comes first.*

**It might be a prompt problem.** Everything the model needs is there, and rewording the instruction fixes the answer. Such problems still exist; they just cover less ground than they used to.

**It might be a model problem.** The right information is demonstrably there, in a sensible place and amount, nothing contradicts it, and the model still fails however you word the instruction. Perhaps the task needs deeper reasoning. The usual fix is a stronger model, not more context.

**The large middle is left.** The model is capable, and was given the wrong information, in the wrong place, or in the wrong amount. Those are context problems, the subject of this series.

So how do you answer the first question?

> **Find the mistake.** After a wrong answer about renewals, a developer reports: "I pasted the rules, the visitor's loan record and the question into a chat with the same model. It answered correctly. So the context is fine, and our instructions must be the problem."

<details>
<summary>Show the mistake</summary>

**The test looked at a different window.** The developer put the rules and the loan record into the chat by hand. That shows that the model can answer when it has them. It does not show that the application sent them. If the loan record is missing from the application's own request, this is a context problem, and the experiment is a strong hint in that direction. Open the log and read the request that was really sent.

</details>

> **Tip.** Log the complete request, as it was sent. If you guess what it held, the repair can land on the wrong layer, and the bug comes back. [Post 02](ctx-002) labels every part of one.

---

## 6. What this series will and will not cover

This series is **framework-agnostic**. The examples use plain Python, the official software development kits (SDKs) of Anthropic, OpenAI and Google, and the MCP reference SDK. We name frameworks (LangChain, LlamaIndex, LangGraph and others) where a pattern comes from them, and teach the shapes underneath. It is a tutorial, not a survey of every framework, database or paper.

<details>
<summary>Show what each part covers</summary>

- **Part I:** the six layers, how they interact, their costs and their failures.
- **Parts II and III:** the four operations that organise every context decision, write, select, compress, isolate; RAG, from chunking to hybrid search, reranking and its limits; tools and MCP ([post 15](ctx-015)); memory of events, facts and skills ([post 16](ctx-016)).
- **Part IV:** production practice, meaning evaluation, structured output, observability, security, privacy, and long context against RAG.
- **Part V:** workflow, and three builds from scratch: a RAG chatbot ([post 28](ctx-028)), an MCP server ([post 29](ctx-029)) and an email-reply agent ([post 30](ctx-030)).

</details>

---

## 7. The plan from here

[Post 02](ctx-002) finds the six layers in a real request. [Post 03](ctx-003) explains how a model reads it: tokens, attention, positions, and the cache of past computation. [Post 04](ctx-004) adds the token budget, and [post 05](ctx-005) the price and the waiting time. [Post 06](ctx-006) names five ways in which a window fails: distraction, confusion, conflict, lost-in-the-middle and tool-storm.

By the end of Part I you can name the layers in a raw request, estimate the tokens, waiting time and dollars of a prompt without running it, lay out a prefix so that it caches, and match a bug report to one of the five failures.

---

## Case file: the enquiry desk

In our invented library, the loan system is now connected. You look after the assistant, which makes 4,000 calls a day on Claude Sonnet 5.6. You have two complaints and the logs.

> **Case question 1.** A visitor was sent to the second floor for the large-print books, which moved to the ground floor in spring. Layer 04 holds both floor plans, old and new, and neither has a date. What do you do?
>
> - **A.** Tell the model in the system prompt to use the newest floor plan.
> - **B.** Take the old floor plan out of the collection that is searched.
> - **C.** Move to a stronger model that can weigh two sources.

<details>
<summary>Check your answer</summary>

**B.** The right fact is in the window, so it is tempting to go straight to the wording. But a wrong fact that looks just as good contradicts it, so the window fails question 1: this is a context problem. Without a date, an instruction has nothing reliable to tell the plans apart, and a stronger model reads the same two plans at a higher price. Job 2, what stays out, repairs it at the source.

</details>

> **Case question 2.** Asked when a book was due, the assistant recited the loan rules in four paragraphs and gave the right date in the last line. The request held what it should. What do you try first?
>
> - **A.** Add an instruction: "Give the date first, in one sentence."
> - **B.** Remove the loan rules from the collection.
> - **C.** Move to a stronger model.

<details>
<summary>Check your answer</summary>

**A.** The information was there and it was used, so question 1 is answered with yes. Next comes the wording, which is also the cheapest thing to try. If it works, this was a prompt problem. Other visitors need the loan rules, and a stronger model is the last resort.

</details>

> **Case question 3.** Each request carries ten retrieved pages of about 1,500 tokens. "Let's send twenty," says a colleague, "so that nothing is ever missing." Do you agree?
>
> - **A.** Yes. The window has plenty of room for ten more pages.
> - **B.** Yes, with an instruction to ignore the pages that do not help.
> - **C.** No. It costs about 120 dollars more a day, and neither complaint was about a missing page.

<details>
<summary>Check your answer</summary>

**C.** Ten more pages are 15,000 tokens, or $15{,}000 \times 2 / 1{,}000{,}000 = 0.03$ dollars a call. At 4,000 calls that is 120 dollars a day, uncached. The first complaint came from a page too many, and twenty pages give an outdated one more chances to slip in. Room in the window is no reason to fill it, and an instruction to ignore a page does not take it out.

</details>

<details>
<summary>Close the case</summary>

Remove the old floor plan, add the one-line instruction, and keep the ten pages. Then test all of it on a fixed set of real questions, the two complaints included. If that set later shows answers that fail because a page was missing, the colleague's idea deserves a trial, and you will have the numbers to judge it.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Treating context engineering as another word for RAG.
2. Rewording, or buying a stronger model, when a fact is missing or outdated.
3. Guessing what the window held.
4. Adding context when you should remove some.
5. Pricing only the user's sentence.

---

## Further reading

- Andrej Karpathy, [post on X](https://x.com/karpathy/status/1937902205765607626) (25 June 2025).
- Lance Martin, ["Context Engineering for Agents"](https://rlancemartin.github.io/2025/06/23/context_engineering/) (June 2025; [LangChain blog version](https://www.langchain.com/blog/context-engineering-for-agents), July 2025).
- Anthropic Engineering, ["Effective context engineering for AI agents"](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) (September 2025).
- IBM Think, ["What is context engineering?"](https://www.ibm.com/think/topics/context-engineering).
- Dex Horthy, ["12-Factor Agents"](https://github.com/humanlayer/12-factor-agents) (2025).
- OpenAI, ["Function calling and other API updates"](https://openai.com/index/function-calling-and-other-api-updates/) (June 2023), and Anthropic, ["Introducing the Model Context Protocol"](https://www.anthropic.com/news/model-context-protocol) (November 2024).
- Lewis et al., ["Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks"](https://arxiv.org/abs/2005.11401) (2020).
- Liu et al., ["Lost in the Middle: How Language Models Use Long Contexts"](https://arxiv.org/abs/2307.03172) (2023).
- Anthropic, ["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing) and ["Models overview"](https://platform.claude.com/docs/en/models/overview) (both consulted 23 December 2026).

---

## What to read next

- **[Post 02 - The six layers of context](ctx-002):** every layer in a real API request.
- **[Post 07 - Write, select, compress, isolate](ctx-007):** if you prefer to start with the verbs.
