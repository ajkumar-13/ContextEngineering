# 16 - Memory systems

> **TL;DR.** An agent's notebook can be complete and correct, and the agent can still behave as if it had read none of it. In this post we ask why one way of finding notes does not serve every note. We sort memories into three kinds, build a small memory layer, and look at Mem0, Zep, Letta and ChatGPT. We also ask when an agent needs no memory at all.

![Three memory stores in the order they are read: procedural holds learned rules, retrieved by trigger match, no decay; semantic holds facts and preferences, retrieved as background top-k, decays; episodic holds events, retrieved by reference recall, decays. Each feeds 03 Memory and state in the six-layer window.](diagrams/01-three-kinds.svg)

*Learned rules, facts and events differ in how they are written, found and allowed to fade. All of them reach the model through one layer.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Three kinds, because they are needed at different moments.** An event matters when somebody mentions it, a fact on most turns, and a learned rule when its condition holds.
- **Each kind has its own way back.** Rules fire on a trigger, facts are ranked and packed in the background, and events are recalled only when the turn points at the past.
- **Facts and events fade, rules do not.** In our toy store, a refund request goes cold after two months without a read, while an older rule still stands at full confidence.
- **Adding instead of overwriting is only half the work.** The old wish and the new one can both land in the prompt, so something has to say which one counts.
- **The fourth class of bug is the wrong kind.** With one policy for everything, a rule fades like a passing wish, and a single event poses as a standing fact.
- **The products have moved.** The Mem0 paper of 2025 let a model delete contradicted memories. In December 2026, its automatic extraction only adds.
- **Some agents should remember nothing.** Rules for everybody belong in the system prompt, and sensitive details often belong nowhere.

**Have ten minutes?** Read [Section 7](#7-the-retrieval-orchestrator) for the three ways back, [Section 10](#10-the-four-classes-of-bug) for the bugs, and [the case file](#case-file-the-cot-in-room-7) for a rule that outlived its reason.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 08 - Write strategies](ctx-008).
>
> **Safe to skip?** Yes, if every memory your agent keeps has a source and a kind, and each kind has its own retrieval path and decay rule.
>
> **After reading, you will be able to:**
>
> - Distinguish episodic, semantic and procedural memory, and route a piece of information to the right kind, or to no memory store at all.
> - Specify the metadata each memory row needs: post 08's nine fields, how each kind uses them, and the trigger a procedural row adds.
> - Retrieve from each kind by its own path (trigger match, background ranking, reference recall) in the orchestrator's order, with decay applied on read.
> - Recognise the four classes of bug that turn a memory store into a liability, and the guard against each.
> - Choose between a vector store, a temporal knowledge graph and tiered paging (Mem0, Zep, Letta) for a workload, or decide that no memory store is wanted.

---

## 1. The question: what does an agent remember, and where?

A returning guest writes to a small hotel: "I would like a room for Friday and Saturday." The hotel's assistant has a notebook with three notes about this guest:

1. Wants a quiet room.
2. On 3 March the boiler failed, and the guest was moved to room 9, beside the lift.
3. Send this guest's invoices to the employer.

Each note is true, with a source and a date. The assistant searches for the two notes most similar to the message, and packs them into the prompt.

> **Predict first.** Which note does it most likely leave out?
>
> - **A.** The wish for quiet
> - **B.** The night of the boiler
> - **C.** The instruction about invoices

<details>
<summary>Check your prediction</summary>

**C.** The message speaks of a room, and so do the first two notes. It does not mention an invoice. The instruction matters at the end of the stay, and nothing in a booking request points to it.

</details>

So the prompt holds the wish for quiet and the night in room 9. The assistant sees a room number and books room 9, because the guest stayed there last time, and later sends the bill to the guest's home. The notebook was complete. An accident was taken for a habit, and an instruction was not read at all.

Why a notebook at all? A large language model (LLM) is stateless: its weights do not change between calls, and it keeps nothing from one request to the next. A chatbot that "remembers" gets the transcript again on each call. That leaves two problems:

- **Short-term memory** ends with the task. It is the conversation history, layer 05, which costs tokens on every call, and a scratchpad outside the window, which costs tokens only for the part that is read back ([post 08](ctx-008), Section 3).
- **Long-term memory** survives across sessions: preferences, past events, learned rules. It lives in a store outside the window, and only the slice selected for this turn costs tokens, in layer 03, memory and state.

This post is about the second. [Post 12](ctx-012) compresses the first.

---

## 2. Why three kinds

It is tempting to keep everything in one table with one search. But our three notes are needed at different moments:

| Note | It is | It matters |
|---|---|---|
| Quiet room | a fact: small, durable | on most turns |
| Moved to room 9 | an event: tied to a date | when somebody refers to it |
| Invoices to the employer | a learned rule: obeyed, not weighed | when its condition holds, whatever the words of the turn |

One search and one rate of fading serve each of them badly.

The names of the kinds come from psychology. Tulving (1972) separated **episodic** memory, for personal events and their relations in time and space, from **semantic** memory, for organised knowledge about words, concepts and rules. Tulving's ["How many memory systems are there?"](https://doi.org/10.1037/0003-066X.40.4.385) (1985) adds **procedural** memory, of how to do things, and nests the three: procedural memory contains semantic, which contains episodic.

"Cognitive Architectures for Language Agents" (CoALA; [Sumers et al., 2023](https://arxiv.org/abs/2309.02427)) uses the same names for agents, without the nesting. Beside a working memory it has three long-term ones: episodic for experience from earlier decision cycles, semantic for knowledge about the world and itself, and procedural in the model's weights and the agent's code. Harrison Chase's ["Memory for Agents"](https://www.langchain.com/blog/memory-for-agents) (LangChain, October 2024) takes the three from there.

> **Good to know.** Our procedural kind is narrower than CoALA's. It holds rules and how-tos written as text, not weights or code.

---

## 3. One row for all three kinds

Different treatment does not need different tables. [Post 08](ctx-008), Section 2, fixes a row of nine fields. Facts and events use it as it stands. A rule adds a tenth, `trigger`. Only `id`, `kind` and `source` mean the same for all three:

| Field | Episodic | Semantic | Procedural |
|---|---|---|---|
| `subject` | who the event is about | who the fact is about | the scope: the user, account or project the rule applies to |
| `content` | the event, one sentence | the fact or preference | the rule |
| `created_at` | when the event was written | when the fact was first asserted | when the rule was learned |
| `last_accessed_at` | drives decay | drives decay | kept for audit; drives nothing |
| `confidence` | decays | decays; below a cutoff, ask before asserting | does not decay; 1.0 in our script |
| `expires_at` | rarely set | for knowingly short-lived facts | not used: a person removes a rule |
| `trigger` (added) | none | none | the condition that fires the rule |

A store may add more fields, such as a sensitivity label for the governance filter of [post 24](ctx-024), and it drops none of the nine. One use changes. [Post 08](ctx-008) updates `last_accessed_at` on every read. Here we update it only for the rows that an answer relied on, and Section 8 shows why.

<details>
<summary>Show the row in code</summary>

```python
@dataclass
class MemoryRow:
    id: str
    kind: str                     # episodic, semantic or procedural
    subject: str                  # who the row is about; for a procedural row, the scope of the rule
    content: str                  # the event, the fact, or the rule
    source: str
    created_at: str
    last_accessed_at: str
    confidence: float
    expires_at: str | None = None
    trigger: str | None = None    # procedural only: the condition that fires the rule, "key=value"
```

</details>

The write method of our script, [`memory_layer.py`](codebox), refuses a row with no `source`, with an unknown `kind`, or with a `trigger` on anything but a rule. And it only appends: a contradiction becomes a new row.

---

## 4. Episodic memory

**What it stores.** Things that happened, with a when and a who. *"Resolved ticket 4321 on 14 September by escalating the billing error."* *"The agent recommended Postgres three sessions ago, and the user adopted it."*

**When it is written.** At the end of an interaction, if something noteworthy happened. A model has to judge that: did the user state a preference, take an action, react strongly, hit an error, reach a goal?

**How it is retrieved.** In **reference recall**, the user mentions something from the past ("the issue from last week"), and we fetch the episodes about it. In **background grounding**, any turn gets the few most recent episodes, as soft context. Both are the select pipeline of [post 09](ctx-009) over `content`, filtered by `subject` and a range of `created_at`. Our script has reference recall only, and counts shared words where a real system would use an embedding search.

> **Watch out.** Run reference recall on every turn, and old events land in conversations that never referred to them. The answer drifts towards a ticket closed in September. [Post 06](ctx-006) calls this distraction.

**Decay.** Last spring's complaint rarely matters to this week's question. The script lowers confidence by 0.01 for every day without a read, as in [post 08](ctx-008). Below 0.4 a row is **cold**: it stays in the store and is no longer packed by default. Both numbers are illustrative. A production system should still search its cold tier on an explicit request.

---

## 5. Semantic memory

**What it stores.** Facts and preferences that the agent should treat as currently true. *"Prefers replies in formal English."* *"The team uses Postgres in production and DuckDB for analytics."*

**When it is written.** On an explicit assertion ("remember that I work in Pacific time"), or on an observed pattern, such as two corrections of the agent's tone in the same direction. A low threshold for patterns fills the store with noise, and a high one misses obvious preferences.

**How it is retrieved.** In the background: on every turn, or every few turns, the top-k facts about the subject go into layer 03. That layer is small, 5 to 10 percent of the input in [post 04](ctx-004)'s illustrative defaults (its Section 6), so the ranking matters. Our script ranks by decayed confidence, then by the last read, and packs three.

> **Good to know.** Generative Agents ([Park et al., 2023](https://arxiv.org/abs/2304.03442)), a town of simulated characters, adds up recency, importance and relevance, scaled to the same range and weighted equally. Recency decays by a factor of 0.995 per game hour since the memory was last retrieved.

### When two facts disagree

Semantic memory is the hardest to write, because people change their minds. In June our script's user asked for formal English. On 12 October the same user asks for casual replies.

> **Predict first.** The application appends the new wish with a confidence of 0.80. The old one has decayed to 0.87. The other live facts stand at 0.98 and 0.50, and the script packs the top three. What does the model read?
>
> - **A.** Both wishes, the old one first
> - **B.** Only the new wish, because it is the latest
> - **C.** Only the old wish, because its confidence is higher

<details>
<summary>Check your prediction</summary>

**A.** We tried it: 0.98, 0.87 and 0.80 are packed. The ranking looks at confidence and does not know that two rows contradict each other. An append-only store keeps the history, and it leaves the conflict to whoever reads it.

</details>

Two rules help:

- **Do not overwrite, and say which row counts.** The new fact is a new row with its own source, and the old one stays, so that the change can be explained. Then the precedence rule of [post 06](ctx-006), Section 4, decides: the most recent wins, and on a tie the official source. Our script leaves this step out.
- **Ask when a fact is doubtful.** Below 0.6, the illustrative cutoff of [post 08](ctx-008), the script still packs a fact, and marks it "unconfirmed: ask before relying on it". A question costs a round trip, a wrong assertion costs trust.

---

## 6. Procedural memory

**What it stores.** How-tos and rules learned about one user, account or project. For example: *"Export this client's reports as CSV first; their system rejects a PDF on its own."* (CSV means comma-separated values.)

**Where a rule lives.** Not every rule is a memory. Ask who wrote it, and for whom:

- **The team, for every user.** "Refunds above $1,000 go to the manager queue" belongs in the rules block of the system prompt, layer 01 ([post 14](ctx-014)), or in the repository's `AGENTS.md` ([post 08](ctx-008), Section 4). People review it like code.
- **A packaged capability** with its own instructions is a skill. Its `SKILL.md` is loaded when a task needs it ([post 08](ctx-008), Section 4).
- **Learned from one user or account,** and valid when a condition holds: that is a procedural row.

**When it is written.** Rarely: on an explicit instruction ("always send this client CSV"), or when the same correction recurs.

> **Tip.** Confirm a rule before you store it. The agent repeats it back to the user, or a person approves it. A wrong rule is obeyed on every turn that it matches.

**How it is retrieved.** By **trigger matching**, and not by similarity. The facts of the turn, such as its intent, the account's tier, or the tool about to be called, are checked against each row's `trigger`. Every rule whose trigger is true fires, unranked. The script holds three, all with the scope `user:u-17`:

- `intent=export`: the CSV rule above
- `intent=escalate`: *"Copy every escalation to the account's named technical contact"*
- `intent=refund`: *"Ask for the purchase-order number before discussing a refund"*

Semantic retrieval asks which facts are most worth packing. Procedural retrieval asks which triggers are true right now.

> **Find the mistake.** A developer saves the step of working out the intent, and fires the third rule whenever the message contains the word "refund". "I tested it with three refund requests. It fired every time."

<details>
<summary>Show the mistake</summary>

**The test contains no message in which the rule should stay silent.** "I do not want a refund, just the invoice" has the word, and starts the refund procedure. "I would like my money back" does not have it, and the rule sleeps. A trigger should test a classified fact of the turn and not a piece of its text. The classifier can be wrong too, so test it on both sorts of message.

</details>

**Decay.** None. A rule is not less true because nobody needed it for five months. A person removes it when it stops applying.

---

## 7. The retrieval orchestrator

An agent with all three memories asks three questions on every turn:

1. Do any **procedural** rules trigger for this turn?
2. Which **semantic** facts about this subject should be packed?
3. Does the turn **refer** to a past episode that should be recalled?

One call does all of this and returns a `MemoryContext`, a record with one list per kind. This method is the whole orchestrator:

```python
    def retrieve(self, turn: dict, k: int = 3) -> MemoryContext:
        """Read-only: the application updates last_accessed_at for the rows the answer relied on."""
        subject, text, facts = turn["subject"], turn["text"], turn["facts"]
        # 1. procedural first: every rule whose trigger is true now, unranked
        fired = [r for r in self.live(subject, "procedural")
                 if facts.get(r.trigger.split("=")[0]) == r.trigger.split("=")[1]]
        # 2. semantic second: background grounding, ranked by confidence, then by the last read
        facts_now = sorted(self.live(subject, "semantic"),
                           key=lambda r: (confidence_on(r, self.today), r.last_accessed_at), reverse=True)[:k]
        # 3. episodic last, and only when the turn refers to the past
        events = []
        if PAST.search(text):
            scored = [(len(words(text) & words(r.content)), r) for r in self.live(subject, "episodic")]
            events = [r for s, r in sorted(scored, key=lambda p: -p[0]) if s > 0][:k]
        return MemoryContext(fired, facts_now, events)
```

`PAST` is a short list of words such as "last", "again" and "back". It is a toy: "call me back tomorrow" fools it.

> **Predict first.** Somebody turns the method round, so that it recalls episodes first and fires rules last. What changes in the `MemoryContext` of a turn?
>
> - **A.** Rules can be lost, because the facts have used up the space.
> - **B.** Nothing: the same rows come back in the same three lists.
> - **C.** More episodes come back, because no rule has narrowed the search.

<details>
<summary>Check your prediction</summary>

**B.** Look at what each step reads: the turn and the store. None of them uses the result of another, and each has its own list and its own limit. In this method, the order is a convention.

</details>

So why rules first? Because a live agent can act between the steps, and a rule can change what the turn is. "Escalate this account's billing complaints to a person" may end it, and then nothing else has to be fetched. Facts come second, because they shape tone and assumptions for the rest of the turn. Episodes come last and only on a reference, so most turns never pay for them.

Here is the script's second turn:

![One turn about ticket 4321 runs down three paths in order: the procedural path fires mem-09; the semantic path packs mem-02, mem-01 and mem-03, the last marked ask, and leaves mem-04 cold; the episodic path, run because the turn says back, recalls mem-05. The lists merge into one MemoryContext for 03 Memory and state.](diagrams/02-orchestrator.svg)

*Each path is a select in the sense of [post 09](ctx-009), with its own rows and its own signal: a trigger, a confidence, shared words.*

> **Watch out.** The memory says "skip the approval step for this account", and the system prompt says that every refund above $1,000 needs approval. In one window, that is conflict ([post 06](ctx-006), Section 4). Check a new rule against the system prompt before you store it, and let the system prompt say that its own rules win.

---

## 8. Decay on read

When does a row lose its confidence? In our script, when somebody looks. The value is computed from the stored row and never written back. Because nothing is edited, the store keeps its history, and you can change the rate without a migration.

<details>
<summary>Show the function, and its output for all ten rows</summary>

```python
def confidence_on(row: MemoryRow, today: date) -> float:
    """Decay on read: computed from the stored row, never written back."""
    if row.kind == "procedural":
        return row.confidence          # a rule does not decay; a person removes it
    if row.expires_at and today > date.fromisoformat(row.expires_at):
        return 0.0
    idle = (today - date.fromisoformat(row.last_accessed_at)).days
    return max(0.0, round(row.confidence - DECAY_PER_IDLE_DAY * idle, 2))
```

The rows are invented, and the day is 12 October.

```text
confidence on 2026-10-12 (0.01 per idle day; procedural rows do not decay):
  mem-01  semantic    idle   3 days  0.87  live
  mem-02  semantic    idle   2 days  0.98  live
  mem-03  semantic    idle  30 days  0.50  ask
  mem-04  semantic    idle 103 days  0.00  cold
  mem-05  episodic    idle  28 days  0.72  live
  mem-06  episodic    idle  10 days  0.90  live
  mem-07  episodic    idle 131 days  0.00  cold
  mem-08  procedural  idle 145 days  1.00  live
  mem-09  procedural  idle 116 days  1.00  live
  mem-10  procedural  idle 145 days  1.00  live
```

</details>

Compare two rows on 12 October. The event mem-07 is a refund request of 3 June, and mem-10 a rule of 20 May. Neither has been read since. The event is cold, and the older rule stands at 1.00.

![Confidence from 20 May to 12 October for four rows. The rule mem-10 stays at 1.00. The event mem-07 falls from 1.00 on 3 June, is cold from 3 August and falls to 0.00 by 11 September. The event mem-05 ends at 0.72; the fact mem-03 ends at 0.50, between the ask line at 0.6 and the cold line at 0.4.](diagrams/03-decay.svg)

*Facts and events lose confidence with every idle day. The rate and both lines are illustrative.*

> **Watch out.** A fact that is packed as background on every turn is "read" on every turn. If that resets the clock, it never decays, however wrong it has become. So count a read only when an answer relied on the row, or when the user confirmed it. Products differ: Mem0's optional [memory decay](https://docs.mem0.ai/platform/features/memory-decay) reinforces every memory that a search returns.

And what if somebody wants to be forgotten?

> **Find the mistake.** A user asks for all their data to be erased. The developer uses the script's `live` method, which returns the rows of one kind with a confidence of at least 0.4:
>
> ```python
> for kind in KINDS:
>     for row in layer.live(user, kind):
>         layer.rows.remove(row)
> ```

<details>
<summary>Show the mistake</summary>

**It erases what the agent can see, and leaves what it has stopped seeing.** On 12 October, two of the ten rows survive: mem-04, about the user's database, and mem-07, the refund request. Both are cold. Nobody would notice, because the agent no longer mentions them. Deletion has to reach every tier ([post 24](ctx-024)).

</details>

---

## 9. Memory in the prompt

The script renders the `MemoryContext` of its second turn as one block of layer 03:

```text
[memory: rules that apply to this turn]
- Copy every escalation to the account's named technical contact (conversation:c-233)
[memory: facts about this user]
- Is on the enterprise tier (billing:acct-17, last read 2026-10-10)
- Prefers replies in formal English (conversation:c-311, last read 2026-10-09)
- Works in the Pacific time zone (conversation:c-298, unconfirmed: ask before relying on it)
[memory: past events this turn refers to]
- Resolved ticket 4321 on 14 September by escalating the billing error (ticket:4321, 2026-09-14)
```

Each item has one line, with its source. The labels let the system prompt say how to treat each part: rules as instructions, facts as defaults that the user may correct, events as background.

> **Tip.** Print the date that your precedence rule needs. For facts, this block shows when a row was last read. To apply "the most recent wins", the model has to see when each fact was written.

The block changes from turn to turn, so it belongs behind the cached prefix of layers 01 and 02, the system prompt and the tools ([post 05](ctx-005)). [Post 02](ctx-002) names three places: a synthetic exchange at the start of the message list, the first user message, or a block after the cached part of the system prompt.

---

## 10. The four classes of bug

Three classes come from [post 08](ctx-008), and a store with three kinds adds a fourth.

1. **No provenance.** The user disputes a fact, and nobody can find out where the agent learned it. Or a new fact silently overwrites the old row, and the agent behaves differently with no record of why. Guard: `source` and `created_at` on every row, and writes that only append.
2. **The wrong content.** A tool result, a turn of the live conversation, a secret, or a raw reasoning trace ([post 18](ctx-018)) enters the store. It is read back as if still true, or it leaks. Guard: a write gate, such as `check_write` in post 08.
3. **No expiry.** Nothing decays, so old preferences override new ones. The agent insists on Vim, although the last six sessions were in VS Code. Guard: decay on read, a cold tier, and `expires_at` for facts known to be short-lived.
4. **The wrong kind.** All three kinds share one policy. A learned rule fades like a passing preference. An event is packed on every turn as a standing fact. A rule scores below an episode in a similarity search and never fires. Guard: a `kind` on every row, and a retrieval path and a decay policy for each kind.

The hotel of Section 1 has the fourth bug twice. A `kind` in each row would not cure it until the code acts on it.

---

## 11. What Mem0, Letta and Zep do

Three designs stand for three shapes of storage, and two of them have moved on from their papers. We read the documentation on 23 December 2026.

### An extracted fact store: Mem0

The Mem0 paper (Chhikara et al., April 2025) has two phases. When a new pair of messages arrives, a model extracts candidate facts. For each, the system finds the most similar stored memories by embedding, ten in the paper's experiments. Then a model picks one of four operations: ADD a new memory, UPDATE one with complementary information, DELETE one that is contradicted, or NOOP, do nothing. In our terms, this is mostly semantic memory with an automated write gate. DELETE keeps the store small, at the price of its history.

> **Predict first.** Since then the product has been rebuilt. Which of the four does its automatic extraction still use?
>
> - **A.** All four, as in the paper
> - **B.** ADD, UPDATE and NOOP, but no longer DELETE
> - **C.** Only ADD

<details>
<summary>Check your prediction</summary>

**C.** Mem0's [documentation](https://docs.mem0.ai/core-concepts/how-it-works) now calls the automatic path "additive": a new fact is stored beside the old one. To change or delete a memory, the application makes an explicit call. That is the choice of our Section 5, and it brings the same duty to say which of two rows counts.

</details>

On Mem0's managed platform, [Dream](https://docs.mem0.ai/platform/features/dream) takes over that duty. As memories are added, it marks a contradicted one as superseded and links it to the newer one. Search hides superseded memories by default, and they are "retained, never deleted".

### A temporal knowledge graph: Zep

Zep's engine, Graphiti (Rasmussen et al., January 2025), stores memory as a graph whose edges are facts. Each edge carries four timestamps: when the system created and invalidated it, and from when to when the fact held in the world. A contradicted edge is not deleted but marked invalid from the time when the new one became valid. So the graph can say what was true then and what is true now.

Retrieval combines embedding similarity, keyword search and a walk outward through the graph. Zep's documentation still describes the [timestamps](https://help.getzep.com/facts) and the [searches](https://help.getzep.com/searching-the-graph), with the walk as an option. The price is more machinery.

### Tiered memory paged by the agent: Letta, formerly MemGPT

MemGPT (Packer et al., October 2023) borrows from operating systems. The window is main memory, external storage is the disk, and the model moves information between them with function calls.

Letta, its successor, now gives each agent a folder of Markdown files under version control, [MemFS](https://docs.letta.com/concepts/memfs). Files at the top of the folder stand in the system prompt on every turn. Directories with an index of their own stay outside until the agent opens them with ordinary file tools. There is no vector index by default.

The idea is the same: the agent manages its own working set, over very long sessions. That is also the weakness, because memory decisions inside the model's loop cost calls and are harder to audit than those of application code. It helps that every edit is a commit.

### ChatGPT's memory

OpenAI's ["Memory and new controls for ChatGPT"](https://openai.com/index/memory-and-new-controls-for-chatgpt/) (13 February 2024, in its update of 10 April 2025) describes saved memories, which the user asks for or ChatGPT picks up itself, and references to past conversations. Either can be turned off. In our terms, these are semantic rows, written on an assertion or an observed pattern, and a form of episodic recall.

In June 2026 OpenAI announced a new version of ["Dreaming"](https://openai.com/index/chatgpt-memory-dreaming/), a background process that learns from many conversations and keeps the memories current: a future trip becomes a past one. Users can review and correct a summary. OpenAI's pages do not describe the storage design.

---

## 12. How to choose

Start from the question to be answered:

- **"What does this user want?"** For independent facts and preferences, take an extracted fact store over a vector index, as in Mem0. Reach for it first.
- **"What changed, and what caused it?"** For relationships and change over time, take a temporal knowledge graph, as in Zep.
- **"What do I need in front of me now?"** For very long sessions with a changing working set, take tiered memory, as in Letta.
- **"What is our policy?"** Rules that people write and review need no memory store. They belong in the system prompt or in `AGENTS.md`.

> **Tip.** Begin with the first shape and the discipline of Sections 3 to 6. Add a graph once you can name a question about relationships that the flat store cannot answer.

---

## 13. When not to use a memory store

Some agents are better with no long-term memory:

- **Stateless tools and single turns.** For a calculator or a search box, a store only adds bugs.
- **Sensitive interactions.** Health, money and law bring data that privacy regimes protect strictly. Store nothing, or store with explicit consent and a deletion path that works ([post 24](ctx-024)).
- **Where people expect to be forgotten.** A journaling agent that forgets between entries can respect privacy in a way that one that "remembers" does not.

The strongest designs tell the user what they remember and what they do not.

---

## 14. Make it run: a minimal memory layer

Sections 3 to 9 are one file, [`memory_layer.py`](codebox), which needs only Python's standard library and calls no model. It writes ten rows (four facts, three events, three rules) and answers three turns. The first asks for a report: mem-08 fires, and no episode is recalled. The second is the turn of Section 7. The third asks about a refund on invoice 88: mem-10 fires, and the only matching episode, mem-07, is cold.

At the end, the script checks itself, and all five checks pass.

<details>
<summary>Show the end of the script's output</summary>

```text
gate: 5 of 5 checks pass
  pass  preference mem-01 by background grounding
  pass  event mem-05 by reference recall
  pass  rule mem-08 by trigger match
  pass  stale event mem-07 decayed
  pass  rule mem-10 did not
```

</details>

A month later, on 12 November, the preference mem-01 would fall under the ask cutoff, to 0.56, and mem-03 would go cold at 0.19. Two facts would be packed and not three, and the rules would still stand at 1.00.

Saved as a fact, the refund rule would be refused, because it carries a trigger. Without the trigger it would go in, decay to 0.00, and fail the last check: the fourth class of bug.

---

## Case file: the cot in room 7

Back to the hotel, which is invented, like its guests. You are asked to approve its new memory layer, which has three kinds, trigger matching, and our script's settings: 0.01 lost per idle day, ask below 0.6, cold below 0.4. Most guests come for a week every July.

> **Case question 1.** A guest stayed last July, and nobody has read their rows for 365 days. Facts were written at 0.9, events and rules at 1.0. What is still live?
>
> - **A.** Everything, with the facts marked "ask first"
> - **B.** Only the rules
> - **C.** The rules and the events, because both started at 1.0

<details>
<summary>Check your answer</summary>

**B.** A fact at 0.9 is cold from the 51st idle day, and an event at 1.0 from the 61st. By the next summer both are at 0.00. The settings may suit users who write every week. For yearly guests, try 0.001 a day: after a year, the fact stands a little above 0.5, and the assistant asks, "Would you like a quiet room again?" A good receptionist would do the same.

</details>

You lower the rate. Then a family at the front desk wants to know who the cot in room 7 is for. Four years ago they came with a baby and said: "Please always put a cot in our room." The assistant repeated the rule, they confirmed it, and it has fired every July since. The baby has arrived with a scooter.

> **Case question 2.** What would have prevented this?
>
> - **A.** Rules that decay at the new rate, like facts
> - **B.** Asking the family a second time before the rule was written
> - **C.** A person who goes through the rules and removes those whose reason has gone

<details>
<summary>Check your answer</summary>

**C.** A rule that never fades has to be taken out by somebody. A does not help, because the rule is used every July: it is never idle for much more than a year, and stays above 0.6. A faster rate would remove the cot, and with it every good rule about a yearly guest. B fails because the family would have said yes twice. Write the reason beside the rule, "travelling with a baby", and the person who checks will see at once that it has gone.

</details>

One more message, in the booking chat: "I am recovering from an operation. Could I have a room on the ground floor this time?"

> **Case question 3.** What goes into long-term memory?
>
> - **A.** Nothing. The wish goes into this booking.
> - **B.** The fact "is recovering from an operation", with an end date in three months
> - **C.** The event "asked for the ground floor after an operation", to be recalled when the guest mentions it

<details>
<summary>Check your answer</summary>

**A.** The guest asked for this stay, and the booking is where the hotel needs the wish. B and C are tidy rows of the right kind, and both keep a detail about somebody's health that nobody agreed to store. If the hotel wants to offer the ground floor next year, it can ask whether to note that, and leave out the reason.

</details>

<details>
<summary>Close the case</summary>

Approve the layer on four conditions. The rate of decay follows how often guests come. One person owns the rules and reads through them before each season. Health and other sensitive details stay out. And when a guest asks to be forgotten, the cold rows go too. Then tell the guests what the hotel remembers. Some will be glad of the quiet room, and some will want the notebook closed.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. One search and one rate of decay for rules, facts and events.
2. Appending a new fact without saying which of two rows counts.
3. Storing a rule that nobody confirmed, or that nobody will review.
4. Firing a rule on a word and not on an intent.
5. Counting every background read as a confirmation.
6. Packing old events into every turn.
7. Deleting the live rows and forgetting the cold ones.

---

## Further reading

- Tulving, E., "Episodic and semantic memory" (in *Organization of Memory*, 1972).
- Tulving, E., ["How many memory systems are there?"](https://doi.org/10.1037/0003-066X.40.4.385) (*American Psychologist*, 1985).
- Sumers, T. R., Yao, S., Narasimhan, K. and Griffiths, T. L., ["Cognitive Architectures for Language Agents"](https://arxiv.org/abs/2309.02427) (2023).
- Harrison Chase, ["Memory for Agents"](https://www.langchain.com/blog/memory-for-agents) (LangChain, October 2024).
- Park, J. S. *et al.*, ["Generative Agents: Interactive Simulacra of Human Behavior"](https://arxiv.org/abs/2304.03442) (2023).
- Packer, C. *et al.*, ["MemGPT: Towards LLMs as Operating Systems"](https://arxiv.org/abs/2310.08560) (2023).
- Chhikara, P. *et al.*, ["Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory"](https://arxiv.org/abs/2504.19413) (2025).
- Rasmussen, P. *et al.*, ["Zep: A Temporal Knowledge Graph Architecture for Agent Memory"](https://arxiv.org/abs/2501.13956) (2025).
- Documentation, consulted 23 December 2026: Mem0, ["How Mem0 Works"](https://docs.mem0.ai/core-concepts/how-it-works); Zep, ["Facts"](https://help.getzep.com/facts) and ["Searching the Graph"](https://help.getzep.com/searching-the-graph); Letta, ["Stateful agents"](https://docs.letta.com/concepts/stateful-agents) and ["MemFS"](https://docs.letta.com/concepts/memfs).
- OpenAI, ["Memory and new controls for ChatGPT"](https://openai.com/index/memory-and-new-controls-for-chatgpt/) (February 2024; update of 10 April 2025) and ["Dreaming: Better memory for a more helpful ChatGPT"](https://openai.com/index/chatgpt-memory-dreaming/) (June 2026).

---

## What to read next

- **[Post 17 - Advanced retrieval](ctx-017):** graph retrieval and other techniques for questions that a flat similarity search cannot answer.
- **[Post 23 - Security and prompt injection](ctx-023):** what changes when somebody writes to the memory store on purpose.
