# 08 - Write strategies

> **TL;DR.** An application built on a large language model (LLM) knows only what is sent with the call, so it takes notes for later. In this post we ask where a note should go, what has to stand beside it, and what should not be written down at all. Saving is the easy part. The hard part comes months later, when a call trusts what it finds, even if the world has moved on.

![Write arrows lead from something worth keeping to four destinations: repository files, written by people and lasting until a reviewed change; a memory store, weeks to months; a scratchpad, one task; an embedding index, until the source changes. Select arrows lead on to layers 01, 03, 03 and 04 of a later call's window.](diagrams/01-four-destinations.svg)

*Write saves information outside the window, and a later select brings it back, each destination through its own layer.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Choose the destination by lifetime and owner.** A fact about one user goes to a memory store, the state of one task to a scratchpad, a rule for everybody to a reviewed repository file, and a long document to an embedding index.
- **A memory row has nine fields, and the fact is one of them.** The others say what it is about, where it came from, and how long to trust it.
- **Three classes of bug spoil a store:** no provenance, the wrong content, and no expiry. A fact that was true when it was written can still be a bug.
- **Two things are written nowhere:** values that hold only for the moment, and secrets. Perfect metadata does not make them acceptable.
- **A pattern that looks for secrets catches the familiar shapes only.** "password: abc" is refused, and "my password is abc" goes in.
- **A rules file is read in every session,** so each line costs tokens every time. Keep it short, and review a new rule like code.
- **An index has to be rebuildable.** Each chunk names its source and its embedding model, and a hash shows when the source has changed.

**Have ten minutes?** Read [Section 2](#2-memory-stores) for the row and its guards, [Section 6](#6-the-what-to-write-where-cheat-sheet) for the table of destinations, and [the case file](#case-file-the-code-of-the-shed) for a note with perfect metadata.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 07 - Write, select, compress, isolate](ctx-007).
>
> **Safe to skip?** Yes, if every piece of state that your agent keeps already has a destination, a recorded source and date, and a way to expire or be reviewed.
>
> **After reading, you will be able to:**
>
> - Choose the write destination for a piece of information (memory store, scratchpad, repository file or embedding index), or decide it belongs in none.
> - Specify the nine metadata fields of a memory row and say what each one is for.
> - Recognise the three classes of bug that turn a memory store into a liability, and the guard against each.
> - Explain how repository files such as AGENTS.md and a skill's SKILL.md reach the window, and why every change to them is reviewed like code.
> - Describe the offline write path of an embedding index and the metadata each chunk must carry so the index can be traced and rebuilt.

---

## 1. The question: where does information go when it is needed later but not now?

One warm day in May, a member of a beekeeping association wants to open hive 7. The association's assistant warns against it: "Hive 7 has a new queen. Do not open it." The queen has lived there for almost a year.

The assistant did not make this up. Last June, another member had written: "Hive 7 has a new queen. Please leave it closed for a week." The assistant saved a note, with source and date: "Hive 7: new queen, do not open." For a week it was even useful.

> **Predict first.** What was wrong with saving this note?
>
> - **A.** Nobody can check where it came from.
> - **B.** It should not have been saved at all.
> - **C.** Nothing said when it would stop being true.

<details>
<summary>Check your prediction</summary>

**C.** The source and the date were there. And for a week the note protected the hive, so writing it was right. It lacked an end, although the member had named one.

</details>

[Post 07](ctx-007) calls this operation **write**: it saves information outside the window, for windows that come later. The act is easy. The difficulty is governance, because some future call will trust whatever was written. Three classes of bug make a store a liability:

| Class of bug | What happens | Guard |
|---|---|---|
| **No provenance** | An entry has no source and no date, so nobody can check or overrule it. | Refuse a write without them. |
| **The wrong content** | A passing value or a secret enters a long-lived store. Later it is read back as if still true, or it leaks. | Refuse the content. |
| **No expiry** | Nothing decays, nobody reviews, nothing is rebuilt. The store drifts away from the world it describes. | An end date, decay, review or a rebuild. |

So **every write carries metadata**: at the least who or what wrote it, when, from what source, and with what confidence. That guards against the first class and prepares for the third. Against the second it does nothing: a secret with a perfect source is still a secret.

> **Good to know.** If the agent wrote an error itself and cites it again, [post 06](ctx-006) treats that as conflict (its Section 8). If somebody planted the entry, it is memory poisoning, an attack, and belongs to [post 23](ctx-023).

What we write comes back through different layers: repository files through layer 01, the system prompt; memory stores and scratchpads through layer 03, memory and state; an embedding index through layer 04, retrieved chunks. That way back is select ([post 09](ctx-009)). We look at the way out.

---

## 2. Memory stores

A memory store keeps what an agent learned about a user, a project or a task ([post 16](ctx-016) is the deep dive). It holds three kinds of data, often in three tables:

- **Episodic**: events with a timestamp. *"User X resolved ticket 4321 on 14 March by escalating to engineering."*
- **Semantic**: facts and preferences. *"User X prefers replies in formal English; uses Postgres in production."*
- **Procedural**: rules and how-tos for one user or client. *"Export this client's reports as CSV first; their system rejects a PDF on its own."*

> **Watch out.** Do not treat all three alike. If the export rule decays like a passing preference, then months later, though nobody has contradicted it, the agent starts to ask how this client's reports are exported. The kinds differ in how they are written, how long they live and who may access them.

### The row

![Three cards for the episodic, semantic and procedural kinds of memory, with an example each, beside a table of one semantic row with its nine fields and values, bracketed as identity, content, provenance and upkeep.](diagrams/02-memory-row.svg)

*One row of a store. Provenance and upkeep take five of the nine fields, and the fact itself one.*

In a SQL table, a document database or a vector index, each row carries at least these nine fields:

| Field | Why |
|---|---|
| `id` | Stable reference for updates and deletes |
| `kind` | `episodic`, `semantic` or `procedural`: different decay and access rules |
| `subject` | The entity the memory is about (a user id, a project id, an agent id) |
| `content` | The fact itself, in whatever representation is used to recall it |
| `source` | Where the fact came from (a web address, a tool name, a conversation id) |
| `created_at` | Timestamp of the original write |
| `last_accessed_at` | Updated on every read; drives decay |
| `confidence` | 0 to 1; lowered as a fact goes unread; decides whether the agent asserts or asks |
| `expires_at` | Optional; some facts are knowingly short-lived ("the user is on holiday until 1 May") |

### When to write

Three triggers recur: the **end of a session** (summarise what the user said today), an **explicit request** ("remember that I work in Pacific time"), and a **contradiction** between a stored fact and this turn's evidence.

Harrison Chase's ["Memory for Agents"](https://www.langchain.com/blog/memory-for-agents) (LangChain, October 2024) names two places for the write. In the **hot path**, the agent decides to remember something, usually with a tool call, before it answers, and the user waits longer. In the **background**, a separate process writes during or after the conversation.

> **Watch out.** When a new fact contradicts an old row, do not overwrite it. The agent's behaviour would change and nobody could say why, because the old value and its source are gone. Write the new version beside the old one. Resolving the conflict is a step of its own.

### When not to write

**Tool results and the conversation itself are not memories.** Both belong to layer 05, conversation history, and both are transient. If a tool returns "temperature: 32" for Mumbai and you save it, every later question about the weather starts from a stale reading. Call the tool again instead. What you may save is a lasting fact that the agent learned from a result, with the tool as its `source`.

**Secrets never enter a store that the agent can write to.** They belong in a secret manager, and are fetched from there per call.

A **write gate** checks each candidate before it is stored. This small one checks the source, not the date. It is from [`memory_store.py`](codebox), where `MemoryRow` holds the nine fields and `origin`, set by the application, says what led to the write:

```python
SECRET = re.compile(r"\bsk-[A-Za-z0-9-]{8,}|\b(password|api[_ ]?key)\s*[:=]", re.IGNORECASE)


def check_write(row: MemoryRow, origin: str) -> str | None:
    """Return why the write must be refused, or None when it may go in."""
    if not row.source:
        return "no provenance: the row has no source"
    if SECRET.search(row.content):
        return "secret: it belongs in a secret manager, not a memory store"
    if origin == "tool_result":
        return "transient: a tool result is called again, not remembered"
    if row.kind not in KINDS:
        return f"unknown kind: {row.kind!r}"
    return None
```

The script offers it the row of the figure, a fact without a source, a message with a key, and a weather reading:

```text
write gate:
  mem-0042: written
  mem-0043: refused, no provenance: the row has no source
  mem-0044: refused, secret: it belongs in a secret manager, not a memory store
  mem-0045: refused, transient: a tool result is called again, not remembered
```

> **Find the mistake.** A developer tells the beekeepers: "The gate refuses secrets, so write anything." The next message reads: "The password for my hive scale is honeybee4."

<details>
<summary>Show the mistake</summary>

**The gate looks for a shape, not for a secret.** Its pattern wants a colon or an equals sign right after the word "password", and here the word is followed by "for my hive scale is". We tried it, and the row is written. Such a pattern is a useful first filter and no permission to be careless. A better one catches more, and some sentence will still get past it.

</details>

### Decay

A simple scheme lowers `confidence` by a fixed amount for every day without a read. Below a cutoff, the agent asks before it asserts. Below a lower threshold, the row moves to a colder tier or is deleted.

> **Predict first.** Suppose the store had such a scheme. The note about hive 7 starts at 0.9 on 1 June, loses 0.01 per idle day, and is asserted down to 0.6 (both illustrative). The week is over on 8 June, and nobody reads the note until 20 June. What does the assistant do then?
>
> - **A.** It asks whether the note still holds.
> - **B.** It still says: do not open.
> - **C.** It ignores the note, because the week is over.

<details>
<summary>Check your prediction</summary>

**B.** After 19 idle days the confidence is 0.9 minus 0.19, which is 0.71, and that is above the cutoff. It would ask from the 31st idle day on. Decay is a guess for facts whose end nobody knows. Here the end was known, so `expires_at` should have held it.

</details>

<details>
<summary>Show the script's output</summary>

The script follows its own row in the same way, from 1 September.

```text
decay of mem-0042 without a read:
  2026-09-01:  0 idle days, confidence 0.90, assert
  2026-09-21: 20 idle days, confidence 0.70, assert
  2026-10-11: 40 idle days, confidence 0.50, ask first
```

</details>

> **Tip.** Tune both numbers to how fast your facts go stale. When a user names an end, such as "for a week", write it into `expires_at`. No decay rate can know it.

---

## 3. Scratchpads

In a **scratchpad**, one agent or sub-agent keeps its working state from one iteration to the next. The simplest is a Markdown file that it extends between tool calls: *"Files A and B are checked. C is still to check. The most likely root cause is X."*

Lance Martin's ["Context Engineering for Agents"](https://rlancemartin.github.io/2025/06/23/context_engineering/) (June 2025) gives it as the first form of write. Anthropic's ["Effective context engineering for AI agents"](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) (September 2025) calls the practice structured note-taking, with Claude Code's to-do list and a custom agent's `NOTES.md` as examples.

It separates what the agent needs to *keep* for the next few iterations from what the model needs *in this call*. Without a scratchpad, the working state lives in layer 05, conversation history. There it competes with everything else for attention and budget, and a compaction step ([post 12](ctx-012)) may summarise it away.

Three patterns recur:

- **Plan and checklist.** Each iteration ticks what it completed and reads the plan again.
- **Findings log.** A research task only appends notes. The orchestrator can compress the log later without losing the trail.
- **Hypothesis stack.** A debugging agent writes down its current hypothesis, the evidence for and against, and the next test. If it is disproved, the agent goes back to the one below it.

One file per task, named after the task id, in a `.scratch/` folder is enough, with read and write tools that reach only that folder.

### The life of a `task.md`

[`task_scratchpad.py`](codebox) replays such a file, with the tool calls stubbed out. It starts with four unchecked items and no notes. After two iterations:

```markdown
# Task: add rate limiting to the /login endpoint

## Plan
- [x] Find where /login is defined (routes/auth.py:42)
- [x] Add a token-bucket limiter (5 attempts / 15 min / IP)
- [ ] Return 429 with a Retry-After header
- [ ] Add a test for the limit and the reset

## Notes
- Existing middleware stack is in app/middleware.py; add the limiter there, not in the route, so it also covers /login/mfa.
- Redis is already a dependency: use it for the bucket, not in-process state.
```

Three moves repeat until all boxes are ticked. **Read** the file to recover the state, **act** on the first unchecked item, and **write** back the result with any note the next iteration will need.

> **Predict first.** All four boxes are ticked. What do you do with the note about Redis?
>
> - **A.** Delete it with the file, because the task is done.
> - **B.** Save it as a procedural row in the memory store.
> - **C.** Move it to a repository file, by a reviewed change.

<details>
<summary>Check your prediction</summary>

**C.** The decision outlives the task and concerns everyone who works on this code. With A, the next task has to rediscover it, or makes the opposite choice. B keeps it, but in the memory of one agent, where no colleague reviews it and other tools may never see it.

</details>

So promote what should last, then delete the file.

---

## 4. Repository documentation: `AGENTS.md`, `CLAUDE.md`, `SKILL.md`

A rule in a repository file is written once and read in later sessions, by every agent that supports the file. These Markdown files are checked into the repository: reviewed, versioned and compared like code. They do the job of layer 01, the system prompt: standing instructions for the session.

`AGENTS.md` is an open, vendor-neutral format, stewarded by the Agentic AI Foundation under the Linux Foundation ([agents.md](https://agents.md/)). `CLAUDE.md` is Claude Code's own file (["How Claude remembers your project"](https://code.claude.com/docs/en/memory)). Both pages were consulted on 23 December 2026:

| | `AGENTS.md` | `CLAUDE.md` |
|---|---|---|
| Read by | Codex, Cursor and others; Aider and Gemini CLI once configured; Claude Code by default when there is no `CLAUDE.md` | Claude Code |
| Best for | portable build, test and style rules | Claude Code commands and conventions |
| Nested files | "The closest AGENTS.md to the edited file wins" | files from the working directory upwards load at launch, none replacing another; a subdirectory's file loads when work reaches it |

If you want both, keep the shared rules in `AGENTS.md`, and import them with the line `@AGENTS.md` into a thin `CLAUDE.md`. Nested files let a large repository carry separate rules for front end and data pipelines. Each nested `AGENTS.md` then needs such a `CLAUDE.md` beside it, or Claude Code skips it by default.

A typical `AGENTS.md` has the same five blocks as the system prompt of [post 14](ctx-014):

1. **Identity**: what this codebase is, in one paragraph.
2. **Rules**: testing requirements, commit conventions, what *not* to refactor.
3. **Format**: how to cite files, write commit messages and lay out responses.
4. **Knowledge**: the build and deploy commands, the names of the key modules.
5. **Tools and commands**: what the agent can invoke, and the project's servers for the Model Context Protocol (MCP), the open protocol that connects external tools ([post 15](ctx-015)).

> **Predict first.** Your team has a 90-line checklist for database migrations, and one session in thirty needs it. Where do you put it?
>
> - **A.** In `CLAUDE.md`, so that no agent can miss it
> - **B.** In a file of its own, with a short description that is always loaded
> - **C.** In a memory store, because it is procedural knowledge

<details>
<summary>Check your prediction</summary>

**B.** With A, 29 of 30 sessions pay for 90 lines that they do not use, and those lines compete with the rules that matter. With C, the checklist sits where no review protects it. In B, the agent always sees that the checklist exists, and reads it when it fits the task.

</details>

One capability, packaged with its own instructions, is a **skill**. In Anthropic's Agent Skills format (["Equipping agents for the real world with Agent Skills"](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills), October 2025), a skill is a directory with a `SKILL.md` and any scripts or resources it uses. The file starts with YAML front matter that must give a `name` and a `description`. The agent loads both into its system prompt at startup, for every installed skill. It reads the rest only when it judges the skill relevant.

### Three rules of thumb

- **Keep the file short.** Every session pays for each line. Claude Code's documentation gives a target of under 200 lines per `CLAUDE.md` and says that longer files "consume more context and reduce adherence".
- **Start from a minimum.** For prompts in general, Anthropic's context engineering article advises to "start by testing a minimal prompt with the best model available", and to add instructions "based on failure modes found during initial testing". A rule added on speculation answers no observed failure.
- **Review every change like code.** A new rule changes future sessions, as an `if` statement changes future runs.

> **Watch out.** A rules file that only grows looks diligent: each incident adds a line, and nobody removes one. Then adherence falls, and sooner or later two rules contradict each other. Claude, the same page warns, "may pick one arbitrarily".

### A specification comes before the code

**Spec-driven development** puts the checked-in file *upstream* of the code. People write and review a specification, which says what to build, under which constraints, and with which acceptance tests. Then the agent implements it.

A `task.md` is the agent's private state for one task. A specification is a contract that outlives the run and can be given to another agent. The two chain together: the specification yields a `task.md`, the agent works through it, and lasting decisions flow back into `AGENTS.md`. A mistake costs one edit in the specification, and another run once it is in a thousand lines of generated code.

---

## 5. Embedding indexes: the offline write side of retrieval

Retrieval-augmented generation (RAG) fetches relevant text at query time and adds it to the window ([post 11](ctx-011)). It can only find what an offline half has written before. [Post 10](ctx-010) covers how to get text out of documents. From there, the minimum is:

1. **Collect.** Pull the canonical version of every document. Keep a hash, a fingerprint of the content, and replace its chunks when it changes.
2. **Clean.** Strip navigation, footers and marketing, normalise whitespace, fix the encoding.
3. **Chunk.** Split prose into chunks of 400 to 600 tokens and code into 200 to 300, with an overlap of 10 to 20 percent, or 50 to 100 tokens on a chunk of 500. These are illustrative starting values. Sentence-aware splitters suit prose, and code splits best by symbol.
4. **Enrich.** Prepend a short context to each chunk. In Anthropic's ["Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval) (September 2024), a model reads the document and the chunk and writes the context, usually 50 to 100 tokens. A cheaper variant prepends the title and the section path.
5. **Embed.** Turn each chunk into a vector with an embedding model. Store it with the text and the metadata.
6. **Index.** Insert the vectors into a vector store (FAISS, Chroma, pgvector, Pinecone, Weaviate). Keep a keyword index beside it, such as BM25 (Best Matching 25, a classic relevance score).
7. **Manifest.** Write one row per source: its hash, the chunks it produced, the version of the embedding model, and the time.

> **Watch out.** Mind the unit of text (illustrative sizes). Embed a document of 5,000 tokens whole, and you retrieve all of it to land on one paragraph. Embed fragments of 50, and each means little on its own. A good chunk can be understood when it is read alone.

Is the enrichment worth it? On Anthropic's own test sets, contextual embeddings cut the share of relevant material missing from the top 20 chunks by 35%. With contextual BM25 added, the cut was 49%, which speaks for the keyword index in step 6 ([post 07](ctx-007), Section 3 has the table).

![A chain of six steps, collect, clean, chunk, enrich, embed and index, with the metadata four steps record underneath, a manifest row per source below, and a select arrow from the index to 04 Retrieved chunks.](diagrams/03-index-write-pipeline.svg)

*Provenance is written along the way: a chunk in the index can say where it came from and which model embedded it.*

Besides the vector and the text, each chunk carries `source_id`, `source_url`, `chunk_index`, `tokens`, `created_at` and `embedding_model`. Without them, nobody can answer "where did this answer come from?", or tell which chunks to replace when a document changes.

> **Predict first.** The product manual was replaced on Monday. On Tuesday the assistant quotes the old edition, and its link opens the new one. What do you compare first?
>
> - **A.** The manifest's hash with the manual's hash today
> - **B.** The chunk size with the new sections
> - **C.** The chunks' embedding model with the query's

<details>
<summary>Check your prediction</summary>

**A.** The search did its work and found the right passage, only in an old copy. If the hashes differ, the new edition was never indexed. If they match, look for old chunks that were never removed. The link misleads, because an address stays the same when the document behind it changes. Chunk size and embedding model affect which passage is found, not its edition.

</details>

> **Watch out.** Suppose you switch the queries to a better embedding model and leave the index alone. If the new vectors have the same length as the old, nothing raises an error. But vectors from two models are not comparable, and retrieval quality collapses. The `embedding_model` field shows the mismatch.

Treat the index like a database: backed up, versioned, and rebuildable from source.

---

## 6. The "what to write where" cheat sheet

Cover the two right-hand columns first. Ask of each row whom or what it is about, and how long it stays true.

| Information | Destination | Lifetime |
|---|---|---|
| The user said "I prefer Markdown tables" | Memory store, kind `semantic` | Months, decays |
| The user resolved ticket 4321 yesterday | Memory store, kind `episodic` | Weeks to months |
| Refunds above $1,000 go to the manager queue | `AGENTS.md` rules block | Until the policy changes |
| The build command is `pnpm run build:prod` | `AGENTS.md` knowledge block | Until the build changes |
| A 90-line migration checklist, rarely needed | A skill (`SKILL.md`) | Until the procedure changes |
| The 200-page product manual | Embedding index | Until the manual changes |
| "Still to check: file C" (mid-task) | Scratchpad | This task |
| A tool returned `temperature: 32` | **Nothing.** It is transient. | None |
| "My access key is sk-..." | **Nothing.** It is a secret. | None |

---

## Case file: the code of the shed

Back to our invented beekeepers. You look after their assistant. It has a memory store with the write gate of Section 2, tools for the hive scales, and a rules file that the committee reviews.

In April a member wrote: "The shed is open again, the code is 4417." The assistant saved that, with source, date and a confidence of 0.9. In August a stranger asked how to borrow the honey extractor. It is in the shed, the assistant explained, and the code is 4417.

> **Case question 1.** The committee has changed the code. What would have prevented this?
>
> - **A.** An `expires_at` in October, at the end of the season
> - **B.** A lower confidence, so that the assistant asks first
> - **C.** Not writing the note at all

<details>
<summary>Check your answer</summary>

**C.** A door code is a secret, and this is the wrong content. The metadata was complete and did not help. With A, the code would still have been given away in August. With B, the assistant asks "Is it still 4417?", which gives it away as well. The gate did not stop it either, because its pattern knows passwords and keys, and not the word "code".

</details>

You go through the store and find four more entries:

1. Member 31 would rather be phoned than written to.
2. Every treatment against mites is entered in the hive book on the same day.
3. Scale at hive 4: 31.2 kg.
4. Still to call back about Saturday: members 12 and 19.

> **Case question 2.** Where do they belong, in this order?
>
> - **A.** Memory store, rules file, nowhere, scratchpad
> - **B.** Rules file, memory store, memory store, scratchpad
> - **C.** Memory store, memory store, nowhere, memory store

<details>
<summary>Check your answer</summary>

**A.** The first is a preference of one person. The second binds everyone, so the committee should review it, and it must not fade because nobody read it for a month. The third is a reading, and the scale can be asked again. The gate should have refused it, so check which origin the application gave it. The fourth is the state of one task, and it is worthless once both calls are made.

</details>

One last row, written 100 days ago with a confidence of 0.9: "Hive 9 is gentle, good for beginners." In July the hive got a new queen, and it has been bad-tempered since. The assistant reads all notes on hives each morning.

> **Case question 3.** Suppose the store used the decay of Section 2. What is the confidence of this row today?
>
> - **A.** 0.00, because 100 days have passed
> - **B.** 0.90, as on the first day
> - **C.** Below 0.6, because the note is no longer true

<details>
<summary>Check your answer</summary>

**B.** Each read updates `last_accessed_at`, so no idle days build up. The number does not know what happened in the hive. A read is not a confirmation, and [post 16](ctx-016) therefore counts only the reads that an answer relied on. Even that is no check of the fact: somebody has to report the new temper, as a new row.

</details>

<details>
<summary>Close the case</summary>

The assistant may keep taking notes, on four conditions. The code is deleted, secrets stay out, and members are told not to send any, because the gate will miss some. The rule about treatments moves to the rules file. Readings and call lists leave the store. And whoever puts a new queen in a hive has its notes checked. Then look once through the whole store: the shed was found because a stranger asked, and that is no way to do an audit.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Writing without a source.
2. Saving a tool result as if it were a memory.
3. Trusting a pattern or good metadata to make a secret safe.
4. Leaving out an end date that the user has named.
5. Deleting a scratchpad before its lasting decisions are promoted.
6. Letting `AGENTS.md` grow without review.
7. Changing a document or the embedding model without indexing again.

---

## Further reading

- Lance Martin, ["Context Engineering for Agents"](https://rlancemartin.github.io/2025/06/23/context_engineering/) (June 2025).
- Harrison Chase, ["Memory for Agents"](https://www.langchain.com/blog/memory-for-agents) (LangChain, October 2024).
- Anthropic, ["How Claude remembers your project"](https://code.claude.com/docs/en/memory) (Claude Code documentation, consulted 23 December 2026).
- Anthropic Engineering, ["Effective context engineering for AI agents"](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) (September 2025).
- Anthropic Engineering, ["Building Effective AI Agents"](https://www.anthropic.com/engineering/building-effective-agents) (December 2024): the model with retrieval, tools and memory as a building block.
- Anthropic Engineering, ["Equipping agents for the real world with Agent Skills"](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills) (October 2025).
- agents.md project, ["AGENTS.md"](https://agents.md/) (consulted 23 December 2026).
- Anthropic, ["Introducing Contextual Retrieval"](https://www.anthropic.com/news/contextual-retrieval) (September 2024).
- Park, J. S. *et al.*, ["Generative Agents: Interactive Simulacra of Human Behavior"](https://arxiv.org/abs/2304.03442) (2023): an early memory architecture for agents.

---

## What to read next

- **[Post 09 - Select strategies](ctx-009):** the way back into the window.
- **[Post 16 - Memory systems](ctx-016):** the memory store of Section 2 in depth, with retrieval and decay for each of the three kinds.
