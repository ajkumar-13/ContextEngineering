# 07 - Write, select, compress, isolate

> **TL;DR.** Memory files, document search, summaries, sub-agents: for every trouble with a context window, somebody has a technique to offer. In this post we sort them all with four words, **write, select, compress and isolate**, after the four strategies of Lance Martin's essay "Context Engineering for Agents". Two questions tell the four apart. One warning: the name of a tool can mislead you about which of them it performs.

![A two-by-two grid with columns into a window and out of the window, and rows one window and several windows. Select, into one window: search a store, pack the best. Compress, out of one window: a summary replaces old turns. Isolate, into several windows: sub-agents, one window each. Write, out to several windows: a memory store or a scratchpad.](diagrams/01-wsci-quadrants.svg)

*The upper two act inside one window, and the lower two reach past it.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **There are four operations.** Write saves information outside the window, select pulls it in, compress shrinks what is inside, and isolate gives a sub-task a window of its own.
- **Two questions tell them apart.** Does information go into a window or out of one? Does the move stay inside one window or span several?
- **Judge an event by the window that the model reads next, not by the tool.** A sub-agent that shortens the conversation performs a compress.
- **Saving a note does not shorten the conversation.** It pays off when a later select brings the note back.
- **Every layer has at least one main operation,** except the user instruction, which none of them touches.
- **For a failing window, look at select first.** It is among the fixes of four of the five failure modes, and packing order, a part of select, helps with the fifth.
- **Compress can lose the reason behind a decision, and isolate can cost more tokens than it saves.** Both need a check.

**Have ten minutes?** Read [Section 1](#1-the-question-what-can-be-done-to-a-context-window) for the two questions, [Section 6](#6-placing-a-technique-in-exactly-one-cell) for the test that settles arguments, and [the case file](#case-file-one-day-in-norfield) to use it.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 02 - The six layers of context](ctx-002), [Post 06 - Five context failure modes](ctx-006).
>
> **Safe to skip?** Yes, if you can place a memory store, a reranker, a rolling summary and a sub-agent under the four words, and name the main operations behind the fixes of each failure mode.
>
> **After reading, you will be able to:**
>
> - Name the four operations of WSCI, place each on the two axes, and state the question each one answers.
> - Classify a context-engineering technique as exactly one of write, select, compress or isolate.
> - Map each of the six layers to the operations that act on it.
> - Name the main operations behind the fixes of each of the five failure modes.
> - Annotate each event of an agent session as W, S, C or I.

---

## 1. The question: what can be done to a context window?

A travelling circus plans its tour with an assistant, built on a large language model (LLM). By September the conversation is thirty towns long, and the assistant proposes a field that the circus left in June. The crew meets in the ring. The lorry driver wants a memory file. The ringmaster wants a search over the tour papers. The bookkeeper wants a shorter conversation, and the juggler a helper for every town.

Who is right? They have brought four answers, and nobody has asked the question. [Post 02](ctx-002) split the window into six layers, and [post 06](ctx-006) named five ways in which it fails. What can we *do* about it?

Lance Martin's essay ["Context Engineering for Agents"](https://rlancemartin.github.io/2025/06/23/context_engineering/) (June 2025) sorts the strategies that it surveys into four groups: saving information outside the window, pulling information into it, keeping only the tokens the task needs, and splitting the context up. It calls them write, select, compress and isolate. This series says **WSCI**, always in that order.

So the driver wants to write, the ringmaster to select, the bookkeeper to compress, and the juggler to isolate. We separate them by two axes of our own:

- **Direction:** does the operation put information *into* a window, or take it *out of* the window?
- **Scope:** does it act inside *one* window, or does it span *several*?

| | **Into a window** | **Out of the window** |
|---|---|---|
| **One window** | **Select:** pull the right items in for this call | **Compress:** shrink what is already inside |
| **Several windows** | **Isolate:** give a sub-task a fresh window of its own | **Write:** save information in a store that later windows can read |

The store can be a file, a database or an index. What goes in need not have been in a window first. Isolate fills new windows: each **sub-agent**, a helper with one part of the task, sees only what that part needs, and only its result comes back into the parent's window.

> **Good to know.** Other authors use other words. Anthropic's ["Effective context engineering for AI agents"](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) (September 2025) has just-in-time retrieval (select), compaction (compress), structured note-taking (write) and sub-agent architectures (isolate). IBM Think's ["What is context engineering?"](https://www.ibm.com/think/topics/context-engineering) names selection, retrieval, compression and storing key facts as memory, and has no counterpart to isolate.

---

## 2. Write: save information for later

**The question it answers:** what should be kept, even though it cannot be paid for on every call?

Write puts information where a later call can find it, outside the live window.

> **Predict first.** The assistant reads a site report of 6,000 tokens and saves one line to its tour book: "Norfield: the gate is 2.9 metres wide." How much shorter is the conversation history on the next call?
>
> - **A.** No shorter at all
> - **B.** About 6,000 tokens shorter
> - **C.** Shorter by the saved line

<details>
<summary>Check your prediction</summary>

**A.** The line in the tour book is a copy, and the report is sent again with the next call. To shorten the history, somebody has to take the report out, and that is another operation, compress. What the write buys is safety: now the report *can* go, and the width of the gate survives.

</details>

Write covers:

- **Persistent memory:** events, facts and preferences, and learned rules ([post 16](ctx-016) calls them episodic, semantic and procedural).
- **Scratchpads and plan files:** intermediate notes, saved to disk so that they survive a long task.
- **Repository documentation:** `AGENTS.md`, `CLAUDE.md` and the `SKILL.md` files of Agent Skills (Anthropic, 2025), written once and loaded when a session needs them.
- **Audit logs:** full transcripts for debugging and evaluation, outside every prompt.
- **The embedding index:** documents are cut into chunks, embedded (turned into vectors that capture their meaning) and indexed before any question arrives.

You pay for a write once: a store insert, and sometimes a model call for a summary. The model benefits only when a select brings it back. [Post 08](ctx-008) goes deep.

> **Watch out.** Do not write everything down. A store whose rows carry no source, date or expiry fills with stale entries, each read back later as if it were true. An error that the agent wrote and keeps citing is conflict ([post 06](ctx-006)). Content planted on purpose is an attack ([post 23](ctx-023)).

---

## 3. Select: pull the right information in for this call

**The question it answers:** of everything that could be included, what does the model need for this call?

The classic case is **retrieval-augmented generation (RAG)**. When a question arrives, a search fetches the few most relevant chunks from a collection far larger than any window, and only those are packed into layer 04, retrieved chunks. RAG is one select among several:

- **Tool selection:** only the schemas relevant to this turn go into layer 02, chosen for example by searching the tool descriptions ([post 15](ctx-015)).
- **Memory recall:** a few facts from a store of the user's history go into layer 03, memory and state.
- **Few-shot example selection:** the two or three examples most like the current input, not a fixed set.
- **History selection:** the last few turns, plus an older one that matches the topic.
- **Loading a rules file:** `CLAUDE.md` or `AGENTS.md` enters the window when a session starts. Martin's essay lists this under select too.

Every select trades **recall against precision**. Recall@N asks whether the right items are among the top N candidates. Precision@k asks how many of the k packed items are right.

> **Find the mistake.** The note about Norfield's gate is always among the 20 candidates, usually in twelfth place. Five are packed, and the answers miss it. The developer raises N from 20 to 100: "Now the search will find it."

<details>
<summary>Show the mistake</summary>

**The search had found it already.** Recall@20 is fine for this note. It is lost between the candidates and the window, and 80 more candidates give it more rivals. Repair the ranking, for example with a second model that scores the candidates again.

</details>

[Post 09](ctx-009) treats select as one pipeline with four levers (query, candidates, re-rank, pack), and [post 11](ctx-011) and [post 17](ctx-017) take RAG apart. Anthropic's ["Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval) (September 2024) measured how often relevant material was missing from the top 20 chunks:

| Added | Failure rate | Reduction from 5.7% |
|---|---|---|
| Contextual embeddings (chunks embedded with a note on their context) | 3.7% | 35% |
| and contextual BM25 (Best Matching 25, a keyword score) | 2.9% | 49% |
| and a **reranker**, a second model that scores the candidates again | 1.9% | 67% |

---

## 4. Compress: shrink what is already inside

**The question it answers:** this information cannot be dropped and cannot be afforded verbatim, so what is the smallest form that still works?

Compress acts on tokens in the window, or about to enter it. It changes how many tokens the content takes, not what it is about.

> **Predict first.** Three parts of about the same length fill the history. Which do you shrink first?
>
> - **A.** Yesterday's discussion of where to put the tent, because it is the oldest
> - **B.** A tool's long weather report, whose wind speed has been used
> - **C.** The last messages, because the model has just read them

<details>
<summary>Check your prediction</summary>

**B.** Ask what you could get back. The tool can fetch the weather report again. Yesterday's discussion is gone for good unless somebody saved it, and the reasons for the decision are in there. The last messages are what the user is talking about right now. Age alone is a poor guide.

</details>

[Post 12](ctx-012) covers six techniques:

1. **Windowing:** keep the last N turns. Cheap, and lossy in a known way.
2. **Summarisation:** a model-written summary replaces a span of the window. It costs an extra call and keeps the gist.
3. **Tool-result clearing:** drop the body of a tool result once the agent has taken what it needed. If it can be fetched again, little is lost.
4. **Priority pruning:** trim the parts with the lowest priority class first. Rule-based and cheap.
5. **Semantic chunking:** summarise the history topic by topic.
6. **Token-level prompt compression:** a small model removes the least informative tokens, as LLMLingua does.

Every lossy technique can drop a fact that a later turn needs. Typically the decision survives, and the reason behind it does not.

> **Watch out.** Do not ship a new summary prompt because its summaries read well. Run it on a replay set, past sessions with listed key facts, and count how many survive. [Post 12](ctx-012) calls that share the information retention ratio, a construct of this series and not a standard metric.

In a long-running agent, compression stops being optional. Claude Code summarises the conversation when it approaches a threshold, the auto-compact window, and you can tell `/compact` what to preserve (["Manage costs effectively"](https://code.claude.com/docs/en/costs), consulted 23 December 2026). The trigger decides *when*. *What* is safe to summarise, someone has to decide.

---

## 5. Isolate: split the work into separate windows

**The question it answers:** can this task be done in pieces, each with its own clean window, instead of one long one?

Two forms:

- **Sub-agents.** A research task splits into "find sources", "read each source" and "synthesise", each with its own window, tools and instructions. The **orchestrator**, the agent that hands out the work, sees each *result* and not the transcript ([post 13](ctx-013)).
- **Sandboxes.** A tool runs in a separate environment, and only a structured result returns. The noisy `npm install` log stays out.

A sub-agent cannot be distracted by clutter that it never sees. Is a clean window also cheaper?

> **Predict first.** One agent can check three contracts of 8,000 tokens in one call, after 2,000 tokens of instructions: 26,000 input tokens. Or three sub-agents take one contract each, with the same instructions. How many input tokens do they use together?
>
> - **A.** About 10,000
> - **B.** About 26,000
> - **C.** About 30,000

<details>
<summary>Check your prediction</summary>

**C.** Each sub-agent reads the instructions and its contract, 10,000 tokens, and three of them read 30,000. The parent then has to read their results as well. Answer A is the size of one window, which is what isolation makes smaller. The bill adds up all the windows.

</details>

Claude Code's documentation says of its agent teams that each teammate runs its own context window, so token usage is roughly proportional to team size (same page). In a long job the sum can turn around, because a single agent rereads its earlier results on every call ([post 13](ctx-013)).

One rule decides most cases: **isolate when the sub-task has a clean input contract and a clean output contract.** "Find the three most relevant papers and return their titles and links" is a good sub-agent: a topic goes in, a short list comes out. "Help me think through the problem" is a poor one, because it has no output that the orchestrator can integrate.

> **Watch out.** Do not split a task that one window holds comfortably. What one sub-agent finds does not reach the others unless somebody passes it on, so the merged answer can contradict itself.

---

## 6. Placing a technique in exactly one cell

The words only help if two people sort alike.

> **Predict first.** The circus has a helper with a window of its own. On Monday it reads forty weather reports that the assistant never sees, and returns one line. On Tuesday it returns a brief that replaces a week of the assistant's own conversation. Which operations are these?
>
> - **A.** Isolate twice, because the helper has its own window
> - **B.** Compress twice, because much text becomes little
> - **C.** Isolate on Monday, compress on Tuesday

<details>
<summary>Check your prediction</summary>

**C.** Look at the assistant's window and not at the helper. On Monday the reports never enter it, so the work was isolated. On Tuesday a week of talk that was in it shrinks to a brief, so the history was compressed.

</details>

This series' rule: classify an event by **what it does to the window the model reads next**, not by the tool that performs it. One event is one operation, and a technique that seems to need two is two events.

- Writing a `CLAUDE.md` is write. Loading it at the start of a session is select.
- A sub-agent that summarises turns 1 to 17 of a long history performs a compress. The sub-agent is only the means.
- **Bookend packing**, which places the best chunk first and the second best last, is the packing step of select ([post 06](ctx-006)).

Ask what the next window gets. Something new from outside: select. The same content in fewer tokens: compress. Only the result of work done elsewhere: isolate. Nothing yet, but a store has gained something: write.

> **Watch out.** A wrong label brings the wrong checks. File the summarising sub-agent under isolate, and you check its contract and cost, while nobody counts the facts that its summary lost.

---

## 7. Mapping the six layers onto WSCI

The operations say *what* to do with context, and the six layers of [post 02](ctx-002) say *where* it lives.

> **Predict first.** Norfield sent its fire rules yesterday. The assistant's search finds nothing about them, while questions about other towns work well. What do you check first?
>
> - **A.** Whether the document was ever chunked and indexed
> - **B.** Whether top-k is too low to reach the document
> - **C.** Whether a summary has pushed the rules out of the history

<details>
<summary>Check your prediction</summary>

**A.** The search works for other towns, so the select step runs. Look in the index first: it is one lookup, and no top-k reaches a document that is not there. Layer 04 needs a write before its select. The rules never were in the history, layer 05, so no summary can have removed them.

</details>

Each layer except the user instruction has a main operation, and most have others for what the main one cannot reach. (MCP is the Model Context Protocol, which connects external tools.)

![A grid of the six layers against the four operations. 01 System prompt: write main, select and compress also. 02 Tools and MCP descriptions: select main, isolate also. 03 Memory and state: write main and select main. 04 Retrieved chunks: select main, write also. 05 Conversation history: compress main, select and isolate also. 06 User instruction: no operation, the trigger.](diagrams/02-layers-to-wsci.svg)

*Read along a row to see which operations can repair a layer.*

<details>
<summary>Show the map as a table, with an example for each layer</summary>

| Layer | Main operation | Also | How it shows up |
|---|---|---|---|
| 01 System prompt | write | select, compress | Rules written once to a versioned file; choosing which rules it carries is [post 06](ctx-006)'s select for confusion; compress it when bloated. |
| 02 Tools and MCP descriptions | select | isolate | Only the schemas this turn needs; a sub-agent gets its own tool set. |
| 03 Memory and state | write, select | none | Facts written between sessions; a few selected back on each call. |
| 04 Retrieved chunks | select | write | The offline write (chunk, embed, index) feeds the per-turn select (retrieve, rerank, pack). |
| 05 Conversation history | compress | select, isolate | Windowing and summaries keep the growing tail in budget; recall brings an older turn back; a sub-agent's transcript stays out. |
| 06 User instruction | none | none | The trigger: placed last, never compressed. |

</details>

No layer needs all four operations. Some need two in sequence: layers 03 and 04 are each written before they are selected. So a select that finds nothing often traces back to a write that never happened.

> **Watch out.** An operation can collide with the lifetime of a layer. Layer 02 belongs to the stable prefix, the beginning of the request that a cache can reuse. Choose the tools afresh on every call, and the cached part ends at the first change ([post 02](ctx-002), Section 11). The answers may improve, but the cache-read tokens fall towards zero and the cost per call rises. Select from a few fixed groups of tools instead.

---

## 8. WSCI and the five failure modes

[Post 06](ctx-006) gives every failure mode a first fix, and its Section 7 names the operations behind the fixes. As a grid:

![A grid of the five failure modes against the four operations, each filled cell naming the fix. Distraction: select, lower top-k, add a reranker. Confusion: select, explicit, motivated, exemplified rules. Conflict: select, provenance stamp and precedence rule; compress, deduplicate the candidates. Lost-in-the-middle: compress, summarise old history; isolate, split across sub-agents; select, dashed, bookend packing. Tool-storm: select, trim the catalogue; isolate, keep long results outside. The write column is empty.](diagrams/03-wsci-vs-failures.svg)

*A provenance stamp records where an item comes from and when it was written.*

**Select stands in four of the five rows.** There, look at select first: fewer chunks or tools, clearer rules, or a rule for which source wins. Lost-in-the-middle touches select as well, because bookend packing is its packing step. When packing no longer rescues the middle, compress and isolate remain.

**Write stands in no row.** What is written acts later, when it is selected. A provenance stamp settles a conflict only when the select step uses it to pick the winner. Write prevents later failures; it does not repair the present one.

---

## 9. A worked walk-through, annotated event by event

A customer-support agent for an online shop has been running for three months (every count and size is illustrative). Each event gets its operation, W, S, C or I, and the number of the layer that it serves.

> **Tip.** Cover the column "Op" with your thumb and fill it in yourself. Ask what happens to the window that the model reads next.

| # | Event | Op | Layer |
|---|---|---|---|
| 1 | Setup: the product manuals are chunked, embedded and indexed. | W | 04 |
| 2 | Setup: tone and refund rules are written to a versioned `AGENTS.md`. | W | 01 |
| 3 | Setup: each customer's profile is stored in a key-value store. | W | 03 |
| 4 | Session start: the rules file is loaded as the system prompt. | S | 01 |
| 5 | Every turn: the 5 most relevant chunks are retrieved and packed. | S | 04 |
| 6 | Every turn: the customer's profile is fetched by customer id. | S | 03 |
| 7 | Every turn: the schemas of the 4 tools that fit the request, from a few fixed groups, are exposed. | S | 02 |
| 8 | After an order lookup: the long record is cleared, once its two needed fields are used. | C | 05 |
| 9 | Turn 20: turns 1 to 17 become a brief of about 200 tokens; turns 18 to 20 stay verbatim. | C | 05 |
| 10 | Turn 20: a preference found in the brief ("prefers email") is written to the profile with its date. | W | 03 |
| 11 | "Build me a refund report": a sub-agent with only the database tools, in its own window, builds it and returns three lines and the file's path. | I | 05 |
| 12 | Session end: the full transcript is written to an audit log, outside every prompt. | W | none |

Where an event seemed to need two operations, we split it. Summarising the history (9) and saving the preference it surfaced (10) are two events, and so are writing the rules file (2) and loading it (4).

Five writes, four selects, two compresses and one isolate: another session will have another count. The engineering lies in the policies that decide *when* each event fires, the subject of posts 08 to 13.

---

## Case file: one day in Norfield

You now look after the assistant of our invented circus. It keeps a tour book for its notes and can start helpers. Today it plans the stop in Norfield.

The town vet wants a list of all 14 animals, with the dates when each was vaccinated and when that runs out. Each animal has a file of about 5,000 tokens, mostly about other things, from hoof care to a dislike of trombones.

> **Case question 1.** How does the assistant get the list?
>
> - **A.** Select: search the files, and pack the five that fit best.
> - **B.** Compress: load all the files, then summarise them.
> - **C.** Isolate: a helper reads them and returns a table.

<details>
<summary>Check your answer</summary>

**C.** The contract is clean on both sides: 14 files in, 14 rows out. The main window receives the table and never sees the 70,000 tokens. Search is made for a few relevant items out of many, and here all 14 are needed. With B, all 70,000 enter the main window first, beside the tour plan, and nothing there needs them.

</details>

Next, the tent. The south end of the meadow has shade, but a gas pipe runs under it, so the tent goes north. That will matter again next year, when somebody notices the lovely shade.

> **Case question 2.** Where does the pipe go?
>
> - **A.** Into the summary of this conversation, with an instruction to keep reasons
> - **B.** Into the tour book, with source and date, to be recalled for Norfield
> - **C.** Into the system prompt, so that every call has it

<details>
<summary>Check your answer</summary>

**B.** The fact has to reach windows that do not exist yet. That is a write, followed next year by a select. The instruction in A is a good idea, but the summary belongs to this conversation. C would work, at the price of sending a fact about one meadow on every call in every town.

</details>

In the evening you read the day's log:

1. The assistant fetches the note about the narrow gate from the tour book.
2. The helper reads the animals' files and returns the table.
3. The assistant saves "Bella's vaccination runs out on 3 June" to the tour book.
4. The hay supplier's long price list is removed, after its one price has been used.

> **Case question 3.** Which letters belong to the four events?
>
> - **A.** S, I, W, C
> - **B.** W, C, W, I
> - **C.** S, C, W, S

<details>
<summary>Check your answer</summary>

**A.** The note comes into the window, the files never do, the date goes out to a store, and the price list leaves the history. B files event 1 under the tour book instead of the window. Both B and C call the helper's work a compress, but nothing in the assistant's window shrank.

</details>

<details>
<summary>Close the case</summary>

Give the animals' files to a helper with a fixed output format, and write the pipe to the tour book with its source and date. So the driver and the juggler were each right, for one job. For the field from June, start with the bookkeeper: thirty towns of talk need a shorter form. Tomorrow, check two things: that the table has 14 rows, and that a new conversation about Norfield really brings the pipe back. A note that nobody selects protects nobody.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Conflating select and compress.
2. Reading only one axis: select and isolate both fill a window, but isolate fills a new one.
3. Writing without a source, a date or an expiry, so that nothing can settle a later conflict.
4. Writing for the model what no select ever brings back.
5. Naming an operation after the tool that runs it.

---

## Further reading

- Martin, L., ["Context Engineering for Agents"](https://rlancemartin.github.io/2025/06/23/context_engineering/) (June 2025): the four strategies that this series abbreviates as WSCI.
- Anthropic Engineering, ["Effective context engineering for AI agents"](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) (September 2025): the same moves under other names.
- IBM Think, ["What is context engineering?"](https://www.ibm.com/think/topics/context-engineering) (consulted 23 December 2026): another vocabulary.
- Anthropic, ["Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval) (September 2024): the failure rates in Section 3.
- Anthropic, Claude Code documentation, ["Manage costs effectively"](https://code.claude.com/docs/en/costs) (consulted 23 December 2026): automatic compaction and the token cost of agent teams.

---

## What to read next

- **[Post 08 - Write strategies](ctx-008):** where to write, and what to write alongside it so that the store stays useful.
- **[Post 09 - Select strategies](ctx-009):** one pipeline with four levers, continued by ingestion ([post 10](ctx-010)) and RAG.
