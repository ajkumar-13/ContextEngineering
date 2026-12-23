# 06 - Five context failure modes

> **TL;DR.** When an application built on a large language model (LLM) starts giving bad answers, the cause is often not the model but the context window, everything it was handed to read. This series names five recurring ways in which it fails: distraction, confusion, conflict, lost-in-the-middle and tool-storm. Each has its own symptom and cheap first fix. But a complaint can sound like one failure and come from another, so we end with a checklist that asks for evidence.

![A grid of the five failure modes against the six layers, with a first-fix column. Distraction starts in 04, also 01 and 05; confusion starts in 01 and 02; conflict has a side in 01, 03, 04 or 05; lost-in-the-middle starts in 04 and 05, also 06; tool-storm starts in 02, also 01 and 05.](diagrams/01-failure-modes-grid.svg)

*The whole catalogue on one page, over the six layers of [post 02](ctx-002).*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Distraction: the wrong material pulls the answer away.** The answer is fluent, and off topic or built on a near miss. Send fewer and better chunks. In one published test, a single passage that resembled the answer was enough to lower performance.
- **Confusion: the right information meets an unclear rule.** The answer breaks a rule or misuses a tool. Make the rules in the system prompt and the tool descriptions explicit.
- **Conflict: two parts of the window disagree.** The answer wavers. Stamp every source with its origin and date, and say which one wins.
- **Lost-in-the-middle: the evidence is there, in a bad place.** Quality drops on long inputs. Put the best evidence at the edges.
- **Tool-storm: the agent keeps calling tools and gets nowhere.** Show it fewer tools, and cap the calls in code.
- **Some failures are none of the five.** A fact that was never sent has to be sent. A fault in the logs is a systems fault. Content that somebody planted is an attack.

**Have ten minutes?** Read [Section 5](#5-lost-in-the-middle) for the test that tells position from length, [Section 7](#7-a-diagnostic-checklist) for the checklist, and [the case file](#case-file-the-quiet-evening) to use it.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 02 - The six layers of context](ctx-002).
>
> **Safe to skip?** You can skip this post if you can map a bug report to distraction, confusion, conflict, lost-in-the-middle or tool-storm, with the layers it starts in and its first fix.
>
> **After reading, you will be able to:**
>
> - Name the five context failure modes and the symptom each produces.
> - Trace each failure mode to the layers of the context window it starts in, and explain its mechanism.
> - Map a bug report to one or two of the five modes with the diagnostic checklist, or rule all five out.
> - Choose the first fix for each mode, and the last resort behind it, without a model upgrade or a framework switch.

---

## 1. The question: which part of the context failed?

"The bot is dumber today." "The agent keeps repeating itself." "It ignored the policy I told it about an hour ago."

In the early months of an LLM project, every bug feels unique. We tweak the system prompt or buy a stronger model, and weeks later the same complaint is often back in another form. A fix does not stick when each report is a story and not an instance of a class. So which failure lies behind a bad answer, and what is the cheapest repair?

### From three kinds of problem to five failures

[Post 01](ctx-001) sorts a bad answer into a context, a prompt or a model problem. Here we go one level deeper and ask what exactly broke:

| What you find | What we call it here |
|---|---|
| A needed fact was never sent, or a false one was | none of the five: repair the source |
| Irrelevant material pulls the answer away | distraction |
| Two parts of the window contradict each other | conflict |
| The evidence sits in a poor place, or under too much text | lost-in-the-middle |
| Tool calls run away and fill the window | tool-storm |
| The information is fine, and rewording repairs the answer | confusion, if a standing rule in layer 01 or 02 was unclear |
| None of this helps | none of the five: a model problem |

By post 01's test, an unclear rule is a prompt problem, because better wording repairs it. We list it here because every call carries those rules, so the failure returns until the layer is repaired. If only one request was badly worded, reword that request.

### Where the names come from

The list starts from Drew Breunig's essay ["How Long Contexts Fail"](https://www.dbreunig.com/2025/06/22/how-contexts-fail-and-how-to-fix-them.html) (June 2025), which describes four failures:

- **Poisoning**, when "a hallucination or other error makes it into the context, where it is repeatedly referenced". We split it into an accidental and a deliberate form (Section 8).
- **Distraction**, when the model over-focuses on a long context and neglects what it learned in training. Here the name means irrelevant material that pulls the answer off course.
- **Confusion**, when superfluous content is used for a low-quality response. That is closest to our distraction. Here the name means the right information handled under unclear rules.
- **Clash**, when new information or tools conflict with what is already there. We call it **conflict**, with the same meaning.

We add **lost-in-the-middle** and **tool-storm**, which takes in the essay's example of a model with too many tools.

Each entry below gives the **symptom**, the **mechanism** in the six layers, the cheapest repair as the **first fix**, and a change of structure as the **last resort**.

---

## 2. Distraction

**Symptom.** The model latches on to a stray phrase or chunk, and the answer is fluent, confident and off topic, or about a near neighbour of the question. Asked about the cancellation policy, the model explains shipping.

> **Predict first.** A help desk retrieves five chunks for each question, and the answer is among them. To be safe, somebody raises that to ten. The newcomers share the subject and do not answer the question. What do you expect?
>
> - **A.** The same quality, because the answer is still in the window
> - **B.** Some answers get worse
> - **C.** Worse answers only once the window overflows

<details>
<summary>Check your prediction</summary>

**B.** Passages that resemble the answer compete with it. The model has no label that says which chunk is the good one, and a near miss looks a lot like a hit. Overflow is a separate problem with an error message of its own. Extra chunks do help when the answer was missing before, so measure both effects.

</details>

**Mechanism.** Distraction starts in layer 04, retrieved chunks, or in layer 01, the system prompt. Either retrieval selects chunks that share words with the question but not its intent, or the system prompt is so broad that the model may wander. Layer 05, conversation history, can distract too, when long older turns were about something else.

Picture attention spread thin: the more irrelevant material there is, the less is left for the part that matters ([post 03](ctx-003)). Chroma's report ["Context Rot"](https://www.trychroma.com/research/context-rot) (July 2025) tested 18 models and points the same way. Even a single **distractor**, a passage close to the answer but not the answer, lowered performance, and the damage grew with the length of the input. A longer window does not cure distraction. It makes room for more of it.

**First fix.** Tighten what you select. Lower top-k, the number of chunks packed into the window. Add a **reranker**, a second model that scores the candidates again so that the weakest are dropped. Check that the embedding model, which turns text into vectors for the search, suits the domain: searching code with a model for prose is a common trap. If the system prompt is broad ("you are a helpful assistant"), narrow it ("you answer only billing questions; decline other topics in one sentence").

**Last resort.** Let a router classify the question and search an index for that topic only. Add a cheap model check, "is this answer on topic?", before it goes out.

> **Watch out.** A stronger model is the tempting repair. While the retrieved set stays full of near misses, you risk the same off-topic answers, more fluent and more expensive.

---

## 3. Confusion

**Symptom.** The right information is demonstrably in the window, and the model still makes the wrong choice. It calls a tool with the wrong argument, reformats a date incorrectly, or applies a policy to a case it does not cover.

**Mechanism.** Confusion is the failure mode of layer 01, the system prompt, and layer 02, tools and MCP descriptions (MCP is the Model Context Protocol). The information was there, under unclear rules. Common shapes:

- A tool description says *"call this when the user asks about orders"* and leaves out *"and never call it for refunds; for refunds use `issue_refund`"*.
- The system prompt states ten rules in prose paragraphs. The model follows the easiest and drops the rest.
- Two tools with almost the same name and description compete.

When a rule is implicit, ambiguous or buried, the model tends to fall back on what its training makes likely. Anthropic's article ["Effective context engineering for AI agents"](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) (September 2025) puts it plainly for tools: "If a human engineer can't definitively say which tool should be used in a given situation, an AI agent can't be expected to do better."

> **Tip.** Turn that into a test. Give a colleague ten real requests and only your tool descriptions. Where the colleague hesitates, rewrite the description.

**First fix.** Make the rules explicit, motivated and exemplified. Replace prose with numbered constraints, each with an example of the mistake it prevents. If a rule is about a tool, move it into that tool's description. [Post 14](ctx-014) has six rules for writing rules: one concept per rule, motivated by failure rather than speculation, positive over negative, specific over vague, examples over instructions for complex formats, and reviewed like code.

> **Find the mistake.** In March, a support bot refunded 4,000 dollars unprompted (an illustrative incident). Its developer adds a line to the system prompt, "Be careful with refunds", and closes the ticket: "The rule is in the window now."

<details>
<summary>Show the mistake</summary>

**The line is in the window, but it gives the model nothing to check.** Does careful mean a limit, a form, or a person to ask? Write the rule from the failure that produced it: *"Never issue a refund above 50 dollars without a manager approval token; in March the bot refunded 4,000 dollars unprompted."* "Motivated by failure" is the easiest of the six rules to skip.

</details>

**Last resort.** Move the constraint out of the prompt and into code. A check before anything is sent ([post 30](ctx-030)), or inside the tool, enforces what the model was only asked to respect.

---

## 4. Conflict

**Symptom.** The answer wavers, or contradicts itself or an earlier turn. The second paragraph says the opposite of the first. Or, over a long conversation, the agent slowly reverses a firm position.

**Mechanism.** Conflict is the cross-layer failure mode: two parts of the window disagree, and nothing tells the model which one wins. The two parts can sit in two layers or in one:

- A memory in layer 03 says that the user prefers Python. A chunk retrieved into layer 04 shows the user writing TypeScript last week.
- Layer 01, the system prompt, forbids an action. A note about an earlier session in layer 03 says "the user explicitly approved this last month".
- Two chunks in layer 04 come from different versions of one document, and both say "current as of 2024".

The model may follow the later version, the more specific one, or the one repeated more often.

> **Predict first.** Researchers gave models the same benchmark tasks in two ways: all the information at once, or in pieces over several turns of a conversation. How did the scores in pieces compare?
>
> - **A.** About the same, because the window ends up with the same facts
> - **B.** Better, because the model could take one step at a time
> - **C.** Much worse, by more than a third on average

<details>
<summary>Check your prediction</summary>

**C.** They were 39% lower on average, over six generation tasks in simulated conversations. The windows did not end up the same: the one in pieces also held the model's own early answers, given before it had all the facts. The model read them again on each turn.

</details>

In this Microsoft and Salesforce study, models often answered too soon and then relied too much on those answers ([Laban et al., 2025](https://arxiv.org/abs/2505.06120)). So the model's own earlier turns in layer 05 can be one side of a conflict.

**First fix.** Stamp every memory and every retrieved chunk with its source and date, a **provenance and recency stamp**. Add an explicit precedence rule to the system prompt: "when sources disagree, the most recent one wins; when the dates tie, the official source wins". Say too that the system prompt's own rules outrank any note. And deduplicate the retrieved set, so that near-identical chunks do not vote twice.

**Last resort.** Resolve the conflict before the model sees it. A small resolver, a separate model call or sub-agent, picks the winner with a reason, and only the winner enters the main window.

---

## 5. Lost-in-the-middle

**Symptom.** Quality is fine on short inputs, and on long ones with the relevant content at the very start or end. When it lands deep in the middle of a long input, the model behaves as if it were not there.

**Mechanism.** Liu et al. (["Lost in the Middle"](https://arxiv.org/abs/2307.03172), 2023) placed one relevant document among 10, 20 or 30 and moved it from first to last. Accuracy was often highest at the start or the end, and dropped significantly in the middle. For GPT-3.5-Turbo with 20 or 30 documents, the worst position scored below 56.1%, its accuracy with no documents at all ([post 03](ctx-003)).

The failure appears when layer 04, retrieved chunks, or layer 05, conversation history, grows long. Layer 06, the user instruction, is involved too: if it is not placed last, the question itself can end up in the middle ("It answers a different question than I asked.").

### Length is a problem of its own

RULER ([Hsieh et al., NVIDIA, 2024](https://arxiv.org/abs/2404.06654)) scores models on 13 tasks at lengths from 4K to 128K tokens. A model's **effective length** is the longest tested length at which its average stays above 85.6%, the score of Llama 2 7B at 4K. In the main table (Table 3), it is shorter than the claimed window for 16 of the 17 long-context models. The seventeenth, Gemini 1.5 Pro, was still above the threshold at 128K, the longest length tested.

![RULER Table 3, claimed window against effective length: GPT-4 128K, 64K; Llama3.1 (70B) 128K, 64K; GLM4 (9B) 1M, 64K; Qwen2 (72B) 128K, 32K; Yi (34B) 200K, 32K; GradientAI/Llama3 (70B) 1M, 16K; Mistral-v0.2 (7B) 32K, 16K; DBRX (132B) 32K, 8K.](diagrams/03-ruler-effective-length.svg)

*For these eight models, the claimed window is two to more than sixty times the effective length.*

For 11 of the 17, the effective length lies between 16K and 64K tokens. These are models of 2023 and 2024. How long is too long depends on the model and the task, so measure it.

> **Predict first.** An assistant answers a question correctly from 3 pages and wrongly from 60. The decisive page is number 31, and nothing contradicts it. Which test tells you whether position is to blame?
>
> - **A.** Move page 31 to the end, and change nothing else.
> - **B.** Send page 31 alone.
> - **C.** Send all 60 pages to a model with a larger window.

<details>
<summary>Check your prediction</summary>

**A.** It changes the position and leaves the amount as it was. If the answer is now right, over several such questions, position is the problem and a better order can repair it. If it stays wrong, look at the amount. Test B changes both at once, so a right answer would not tell you which one mattered. Test C changes the model as well.

</details>

**First fix.** Bookend packing. Place the highest-ranked retrieved chunk first and the second-highest last, with the weaker chunks in the middle and the user instruction after them all. For history, summarise older turns into a short brief near the start of the message list, and keep the recent turns verbatim at the end.

![Five ranked chunks followed by the user instruction, packed in score order 1, 2, 3, 4, 5 and in bookend order 1, 3, 4, 5, 2, over a shaded middle of the chunks; chunk 2, outlined, moves from the middle to the end.](diagrams/04-bookend-packing.svg)

*The same five chunks, packed two ways. Only the order changes.*

> **Watch out.** Do not ship a new order on faith. Where position matters little, nothing improves, and only an evaluation set that compares both layouts will tell you ([post 20](ctx-020)).

**Last resort.** When order no longer rescues the middle, make it shorter: select more tightly, compress hard ([post 12](ctx-012)), or split the work across sub-agents with shorter windows ([post 13](ctx-013)).

---

## 6. Tool-storm

**Symptom.** An agent calls one tool again and again with slightly different arguments and never answers, or calls many tools and uses no result. Cost and latency spike, and the trace, the record of its calls, looks like a panicked search. One wrong call is confusion; a run of them is a tool-storm.

**Mechanism.** Tool-storm is the failure mode of layer 02, tools and MCP descriptions. Layer 01, the system prompt, shares the blame when it sets no limit. Three causes are common:

1. **The catalogue is too large.** The model may not tell the right tool apart. It tries several, gets ambiguous results, and tries more. Breunig's essay reports a run in which a compressed (quantised) Llama 3.1 8B failed with all 46 tools of the GeoEngine benchmark, although the context fitted its window, and succeeded with 19. That shows a failure to choose, not yet a storm.
2. **The descriptions are too vague.** Nothing says when to call the right tool, so the model picks the closest-sounding name and gets a result of the wrong shape.
3. **There is no stop condition.** Nothing says when to answer with what the agent has, so a failed call reads as a reason to try again.

Large results make a storm worse. They are appended to layer 05, conversation history, where they crowd out the task, push the question and the earlier evidence towards the middle, and make every later call of the loop more expensive.

**First fix.** Trim the catalogue to the tools that this conversation needs, for example by searching the descriptions as if they were documents ([post 15](ctx-015)). Let each description say when not to call the tool. Add a budget rule to the system prompt: "at most three tool calls per turn; after three, answer with what is known". Cap the size of a tool result in the wrapper code, not in the prompt.

> **Find the mistake.** An agent makes ten calls on hard questions. Its developer adds the budget rule and reports: "Capped at three."
>
> ```python
> SYSTEM = "... At most three tool calls per turn."
>
> def answer(messages):
>     while True:
>         reply = call_model(SYSTEM, messages)
>         messages.append(reply)
>         if not reply.tool_calls:
>             return reply.text
>         messages += run_tools(reply.tool_calls)
> ```

<details>
<summary>Show the mistake</summary>

**Nothing in this loop counts to three.** The rule may bring the average down, but an instruction is a request and not a limit. On a hard question, the model can ask for a fourth call, and `while True` runs it. Count the calls in the loop. When the budget is spent, refuse further calls and ask once more for an answer from what is known. Keep the rule in the prompt too, so that the model can plan for the limit.

</details>

**Last resort.** Let a deterministic router pick two or three tools for the question, so that the model never sees the full catalogue.

---

## 7. A diagnostic checklist

When a report arrives, open the logs and the request that was really sent. First rule out two things:

- **A systems fault,** which the logs show directly: a rate-limit error, a response cut off at its token limit, a malformed tool return.
- **A missing or false fact.** If the right fact was never sent, send it. If a false one was, correct it at its source.

> **Watch out.** Diagnose from the window and not from the complaint. "It forgot what I told it" sounds like lost-in-the-middle, so a team reorders the history. If the memory was never written, that repairs the wrong layer.

Then ask five questions, in order:

![Five numbered questions down a spine, each with a yes arrow to the mode it names and the place to look first: distraction, confusion, conflict, lost-in-the-middle, tool-storm. A report with no yes reaches a dashed box: none of the five.](diagrams/02-diagnostic-walk.svg)

*Do not stop at the first yes.*

1. **Is the answer off topic, or built on a passage that does not answer the question?** Distraction.
2. **Does the answer break a rule, or misuse a tool, that is in the window?** Confusion. If the rule is already clear and rewording changes nothing, it is a model problem.
3. **Do two parts of the window disagree, or does the answer contradict itself or an earlier turn?** Conflict.
4. **Does quality drop only when the input is long, although the relevant content is in it?** Lost-in-the-middle, or sheer length. Move the evidence to the end: if that helps, pack with bookends; if not, compress.
5. **Is the trace full of tool calls that make no progress?** Tool-storm.

The first three need the answer, the window and the conversation; the fourth, the task at two input lengths; the fifth, the trace. A report can earn two yeses: a long history that also holds two disagreeing memories is both conflict and lost-in-the-middle, and gets both first fixes. If a report earns none, reword the request. If that does not help, it is a model problem ([post 01](ctx-001), Section 5).

### Signals, and the way to the next post

Three modes leave numbers that can raise an alarm before users complain. The last column sorts the fixes by the operations of [post 07](ctx-007), write, select, compress, isolate (WSCI), after Lance Martin's essay ["Context Engineering for Agents"](https://rlancemartin.github.io/2025/06/23/context_engineering/).

| Failure mode | Signal to watch | Main WSCI operations of its fixes |
|---|---|---|
| Distraction | **precision@k**, the share of the k packed chunks that were relevant, falls | Select |
| Confusion | no clean counter | Select (of rules) |
| Conflict | no clean counter | Select, compress (deduplicate) |
| Lost-in-the-middle | accuracy falls as inputs grow | Compress, isolate |
| Tool-storm | tool calls and tokens per turn jump above their usual band | Select, isolate |

Lost-in-the-middle touches select as well, because bookend packing is its packing step ([post 09](ctx-009)). Where there is no counter, use an **LLM judge**, a second model call that grades sampled transcripts against the rules and sources in the window. [Post 22](ctx-022) builds these signals.

---

## 8. The one failure mode that is not on this list

**Memory poisoning** looks like confusion or conflict: a memory from an earlier session misleads the current one. But the cause lies upstream: it should never have been written.

If the agent wrote an error and keeps citing it, treat it like a conflict: an entry with a source and a date can be checked and overruled. If somebody planted it, it is an attack. One route is indirect prompt injection, through a document that the model reads ([Greshake et al., 2023](https://arxiv.org/abs/2302.12173)). The defences are then architectural, and [post 23](ctx-023) covers them.

> **Watch out.** Do not file a planted memory under conflict and stop there. A precedence rule may even help the attacker: if the most recent entry wins, the planted one only has to be newer.

---

## Case file: the quiet evening

A mountain rescue service, invented like its numbers, tests an assistant that briefs the duty team. It runs on Claude Sonnet 5.6. Tonight nobody is out on the mountain, so the team runs three drills. You read the logs, which show no systems fault.

**Drill 1.** The assistant suggests the helicopter, in a wind in which the team never flies. The whole request has 2,000 tokens:

```text
01  Take care with the helicopter
    in strong wind.
02  request_helicopter(place)
    "Request the helicopter."
04  Weather, 18:00
    Wind on the ridge 70 km/h.
06  Drill: twisted ankle at the
    upper hut. Brief us.
```

> **Case question 1.** Which failure is it, and where do you look first?
>
> - **A.** Distraction: at the weather report in layer 04
> - **B.** Lost-in-the-middle: at the order of the parts
> - **C.** Confusion: at the rule in layer 01 and the tool in layer 02

<details>
<summary>Check your answer</summary>

**C.** The wind was in the window, and the answer was on topic. What is missing is a rule that can be followed: "strong" has no number, and the tool does not say when not to call it. Write the service's own wind limit into both. (Call the limit a missing fact, if you like: the repair is the same.) Position is a poor suspect in a request this short.

</details>

**Drill 2.** The briefing says that the north path is open, and two paragraphs later that a rockfall has closed it. Layer 04 holds two path reports without dates, and new ones arrive every day. A volunteer deletes the false one, and the next briefing is right.

> **Case question 2.** What do you do about it?
>
> - **A.** Stamp every report with source and time, and add a rule for which one wins.
> - **B.** Close the ticket, because the false report is gone.
> - **C.** Lower top-k, so that only one report reaches the window.

<details>
<summary>Check your answer</summary>

**A.** This is conflict. Post 01's outdated floor plan could simply go. Path reports keep coming, and the next two that disagree will bring the failure back. With C, one report is left and the contradiction is out of sight, but nothing makes sure that it is the right one. For a team on a mountain, the rule should also make the briefing say that the reports disagreed.

</details>

**Drill 3.** "It forgot what the caller told us," says the duty leader. The caller speaks only Italian, and the briefing leaves that out. The call note was sent, near the front. After it come nine calls to `get_map` for almost the same valley, each returning 12,000 tokens. The briefing uses none of them. In drills with one map, the note is never missed.

> **Case question 3.** What do you repair first?
>
> - **A.** Memory: save the note to layer 03, so that it cannot be forgotten.
> - **B.** The tool loop: cap the calls in code, and the size of a map result in the wrapper.
> - **C.** The model: the fact was in the window and was not used.

<details>
<summary>Check your answer</summary>

**B.** Nine calls without progress are a tool-storm, and it put 108,000 tokens behind the note. Question 4 earns a yes as well, because quality drops only when the input is long. But the storm makes the input long, so start there. The note was already in the window, so saving it elsewhere repairs nothing that was broken. And before you blame the model, post 01 asks for a sensible place and amount.

</details>

<details>
<summary>Close the case</summary>

Three drills, three failures: an unclear rule, two undated reports, and a loop without a limit. Make the three repairs, then run the same drills again, together with the ones that went well, because one good briefing proves little. The wind limit matters too much to rest on a sentence, so let code refuse the request above it. And the duty leader decides, whatever the assistant suggests.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Buying a stronger model before you look at the window.
2. Answering confusion with more rules, when it needs clearer ones.
3. Settling a conflict by deleting one source, so that the next pair brings it back.
4. Shipping a new packing order without measuring it.
5. Blaming a tool-storm on the model, when catalogue, descriptions and stop condition are yours.
6. Diagnosing from the complaint.

---

## Further reading

- Drew Breunig, ["How Long Contexts Fail"](https://www.dbreunig.com/2025/06/22/how-contexts-fail-and-how-to-fix-them.html) (June 2025).
- Laban, P. *et al.*, ["LLMs Get Lost In Multi-Turn Conversation"](https://arxiv.org/abs/2505.06120) (2025).
- Liu, N. F. *et al.*, ["Lost in the Middle: How Language Models Use Long Contexts"](https://arxiv.org/abs/2307.03172) (arXiv 2023, TACL 2024).
- Hsieh, C.-P. *et al.*, ["RULER: What's the Real Context Size of Your Long-Context Language Models?"](https://arxiv.org/abs/2404.06654) (NVIDIA, 2024).
- Hong, K., Troynikov, A. and Huber, J., ["Context Rot: How Increasing Input Tokens Impacts LLM Performance"](https://www.trychroma.com/research/context-rot) (Chroma, July 2025).
- Anthropic Engineering, ["Effective context engineering for AI agents"](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) (September 2025).
- Greshake, K. *et al.*, ["Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection"](https://arxiv.org/abs/2302.12173) (2023).

---

## What to read next

- **[Post 07 - Write, select, compress, isolate](ctx-007):** the four operations behind these fixes.
- **[Post 20 - Evaluation](ctx-020):** measuring a failure before and after its fix.
