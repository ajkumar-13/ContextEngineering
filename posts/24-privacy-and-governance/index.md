# 24 - Privacy, PII, and data governance

> **TL;DR.** An assistant built on a large language model (LLM) can keep people's data for longer, and in more places, than anybody intended. No attacker is needed. In this post we follow personal data into the window and out into its copies, and decide what each copy may hold, how long it lives, and who may see it. Then somebody asks to be forgotten, and we count the copies that we missed.

![Four channels, memory rows, retrieved chunks, tool results and the user message, cross one detect-and-redact gate into layers 03, 04, 05 and 06 of the window; the assembled prompt goes to the model and, as a copy, to the trace store.](diagrams/01-one-gate-two-copies.svg)

*One gate at the boundary, two copies after it: the window that the model reads, and the trace store, which keeps a record of every call.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **One message becomes many copies.** It is sent again with every later call of the conversation, and the trace store keeps each prompt.
- **Four of the six layers bring in personal data:** memory, retrieved chunks, conversation history with its tool results, and the user's message.
- **The two copies need two rules.** The model gets real values when the task needs them. The trace store gets placeholders, and a separate vault holds the values.
- **Zero data retention covers the provider's side, and not all of it.** It leaves out some features and some models, and it does nothing for your own stores.
- **Deleting the memory rows is not an erasure.** In our toy store, it removes 2 of 14 copies of one customer.
- **Searching traces by user is not enough either.** A colleague's call can hold the same customer.
- **Filter by tenant before you rank.** Without the filter, all five ordinary questions of one shop bring up the other shop's text.

**Have ten minutes?** Read [Section 3](#3-detection-and-redaction-at-the-trust-boundary) for the gate, [Section 5](#5-memory-governance-consent-persistence-and-the-right-to-be-forgotten) for the erasure, and [the case file](#case-file-lakeside-hill-farm-and-a-peanut) for a rule that protects privacy and seems to endanger a child.

</details>

> **Before you start.** This is not legal advice. We name the General Data Protection Regulation (GDPR) of the European Union to explain what engineers have to build. What it asks of your product is a question for counsel and your data-protection officer.
>
> **Prerequisites:** [Post 22 - Observability, tracing, and cost](ctx-022), [Post 23 - Security and prompt injection](ctx-023).
>
> **Safe to skip?** Skip it if every store that holds a copy of a prompt already has a retention rule the store enforces and a tested deletion path, and every retrieval and memory read is scoped to one tenant by a filter that fails closed.
>
> **After reading, you will be able to:**
>
> - Trace where personally identifiable information enters the context, layer by layer, and every store that keeps a copy of it, the trace store first.
> - Place a detect-and-redact gate at the trust boundary, and decide separately for the window and the trace store whether a value is redacted or kept.
> - Set retention and residency for logged prompts, and say what a provider's zero-data-retention terms cover and what they leave to the application.
> - Gate memory writes on sensitivity and a recorded lawful basis, and fan one erasure request out to every store that holds the person's data.
> - Enforce tenant isolation in retrieval and memory with a scope filter that fails closed, and test it with a cross-tenant leak test.

---

## 1. The question: where does regulated data go once it enters the context?

Every night at two, a program asks an assistant whether Juno, aged eight, may eat the satay. Juno has a severe peanut allergy, so the answer is no, and the program is content.

Juno went to a holiday camp in July. In September the family closed its account on the booking platform and asked for everything to be deleted. The profile is gone, and so are the bookings. But in June a developer had frozen a good conversation as a test. Nobody attacked anyone, and nobody lost a password. The platform has forgotten that it remembers.

**Personally identifiable information** (PII) is information that identifies a person, directly or in combination with other data. An email address usually does it alone. "The child at Lakeside with the peanut allergy" may do it too. Where does such data go?

> **Predict first.** Juno's parent mentions the allergy once, in the first message of a conversation. The conversation has four turns, and in each turn the assistant calls the model five times. Nothing is summarised or cleared. How many prompts in the trace store hold the allergy?
>
> - **A.** One
> - **B.** Four
> - **C.** Twenty

<details>
<summary>Check your prediction</summary>

**C.** The model remembers nothing between calls, so the application sends the whole history again with each one. The message is part of all $4 \times 5 = 20$ prompts, and the trace store keeps every prompt. Answer B counts turns, and the parent sees only those. If the assistant also saves the allergy as a memory, it returns in the prompts of next summer.

</details>

The store of [post 22](ctx-022) keeps the full prompt and response of each call, because without them you cannot explain an answer. So it is a second copy of what users said, kept longer than the call, and read by everyone who debugs.

Security ([post 23](ctx-023)) asks what an adversary can do to your context. **Governance** asks what your own application does with data that arrived honestly.

---

## 2. Where regulated data enters the context

Start with a **data map**: every way by which personal data can reach a prompt. Of the six layers of [post 02](ctx-002), your team writes two. The other four fill up from outside.

- **Layers 01 and 02, the system prompt and the tool descriptions**, those of the Model Context Protocol (MCP) included. They are reviewed like code, and no personal data belongs there.
- **Layer 03, memory and state.** Long-term memory ([post 16](ctx-016)) collects exactly what privacy law cares about: "works for X", "mentioned a diagnosis".
- **Layer 04, retrieved chunks.** Retrieval-augmented generation (RAG, [post 11](ctx-011)) searches a corpus. If that corpus holds support tickets, a customer's ticket enters the prompt whenever it matches a question, whoever asks.
- **Layer 05, conversation history**, with earlier messages and all tool results. A tool that looks up an account may return the whole record: plan, address, past tickets.
- **Layer 06, the user instruction.** You control this one least. People paste contracts, health records, and details of other people who never used your product.

> **Watch out.** A real customer makes a vivid worked example for the system prompt. That person is then sent with every call, for every user. Invent one.

Now write beside each channel the most sensitive kind of data that it can carry. For the camp platform, that is "health of a child" in all four.

---

## 3. Detection and redaction at the trust boundary

The place to act is the **trust boundary**, where text from outside crosses into the context, before anything is copied. [Post 23](ctx-023) filters at the same place, and the two checks can share one pass. One looks for text that wants to give orders, the other for data that needs protection.

### Finding it

Three techniques work in layers, the cheapest first:

1. **Patterns with a check** find what has a fixed form: card numbers, national identifiers, email addresses, phone numbers. A checksum makes them precise: card numbers satisfy the Luhn check, and an order number that only looks like a card usually does not.
2. **Named-entity recognition (NER)** uses a small model to find names of people, places and organisations, for far less per call than an LLM.
3. **An LLM classifier** reads for meaning, and catches "the patient in bed 4" or "her account balance". It costs a model call per check, so keep it for high-risk paths.

[Presidio](https://presidio.dataprivacystack.org/), an open-source project that began at Microsoft and is now run by its community, packages the first two: "Named Entity Recognition, regular expressions, rule based logic and checksum". It can replace, redact, mask, hash or encrypt what it finds. Its documentation warns that "there is no guarantee that Presidio will find all sensitive information" (consulted 24 December 2026).

> **Tip.** The surest detector is a form. If parents type an allergy into a field called "Allergies", your code knows what it holds, with no model and no guess. Leave the free text to the detectors.

### Replacing it

**Redaction** swaps each value for a typed placeholder, such as `<PERSON_1>`, so that the sentence still reads. The list of which placeholder stands for which value goes into a **vault**, which fewer people may open than the traces. If the same people can read both, the placeholders protect nobody. And even a good vault gives you pseudonymisation and not anonymity: while the vault exists, there is a way back to the person.

Redaction can also destroy the task. "Email Tom Okafor at tom.okafor@example.org" becomes "Email `<PERSON_1>` at `<EMAIL_1>`", and no model can do that. Masking everything also empties your traces of what you need for debugging ([post 22](ctx-022), Section 8). So the two copies get two policies:

- **The window** gets placeholders when the model does not need the values, as in a summary. If the task is about the person, the assistant would promise to write to `<PERSON_1>`, or ask for the address it was given.
- **The trace store** gets placeholders for every field that your policy names, whatever the task.

In [`pii_gate.py`](codebox), the detectors are patterns plus a list of first names standing in for an NER model. The gate itself is short:

```python
def gate(call_id: str, task: str, text: str, trace_store: list, vault_store: dict) -> str:
    """Run once at the trust boundary. Returns what the model receives; writes the trace and the vault."""
    hits = detect(text)
    redacted, vault = redact(text, hits)
    trace_store.append({"call": call_id, "task": task, "prompt": redacted})   # always the redacted copy
    vault_store[call_id] = vault                                              # kept apart, tighter access
    return redacted if task == "summarise" else text                          # raw only when the task is the PII
```

![The prompt of call-01 passes the detectors in order: patterns find a card and an email, the name list a person, and the classifier is not run. Placeholders go to the trace store and the window, the values to a vault.](diagrams/02-redaction-gate.svg)

*The task is a summary, so the window gets placeholders too.*

We send twenty invented prompts through it, ten summaries and ten actions, with 42 personal values. All 42 are caught, and none of them reaches the trace store. The ten actions still reach the model with their values.

What does 42 out of 42 prove? Only that the plumbing works, because we wrote the prompts for these detectors. Measure the detection rate on your own data. And something did slip through: "the patient in bed 4 has a penicillin allergy" passed every pattern and the name list, and now stands in the trace store in plain text.

<details>
<summary>Show the script's output</summary>

```text
detect-and-redact gate: 20 prompts, 42 seeded values
  CARD      4 caught
  NINO      2 caught
  EMAIL     9 caught
  PHONE     7 caught
  PERSON   20 caught
  missed    0
card-shaped order number 1234 5678 9012 3456: Luhn fail, left in the text
context-dependent health detail: not caught (a case for the classifier layer)
to the model: 10 summarise prompts redacted, 10 act prompts sent with the values
to the trace store: 20 records, 0 seeded values found
example, call-01:
  trace: Summarise this ticket: <PERSON_1> (<EMAIL_1>) says her card <CARD_1> was charged twice.
  vault: <CARD_1> = 4111 1111 1111 1111, <EMAIL_1> = priya.raman@example.com, <PERSON_1> = Priya Raman
gate: pass
```

</details>

> **Find the mistake.** A team builds the gate into its service and checks the summaries: the model sees placeholders and no names. "So no names are stored either," says the report.
>
> ```python
> def handle(request):
>     log.info(request.text)                 # for debugging
>     request.text = redact_all(request.text)
>     answer = call_model(request.text)
>     trace_store.append({"prompt": request.text, "answer": answer})
>     return answer
> ```

<details>
<summary>Show the mistake</summary>

**The logger runs before the gate.** The first line writes the raw text to a log that nobody thought of as a store of personal data. The team looked at what the model saw, and that says nothing about the other copies. Search every log for a value that you sent in yourself, such as a test customer's email address. Whatever turns up was written upstream of the gate.

</details>

Our own script has such a gap: it redacts prompts and never looks at answers. In a real system the response passes the gate as well, or "I have emailed Tom Okafor" goes into the trace as it stands.

> **Watch out.** Placeholders are numbered afresh in each call, so `<PERSON_1>` is somebody else in every trace. Group traces by placeholder and you merge strangers. If you need to follow one person from trace to trace, use a mark made from the account, as in the case of [post 22](ctx-022).

---

## 4. Retention and residency of logged prompts

### How long?

Without a rule, a trace store only grows, and each extra day is more to leak and more to search. The GDPR allows personal data to be kept in a form that identifies people "for no longer than is necessary" for the purposes of the processing (Article 5(1)(e)). It gives no number of days. You choose one, with counsel.

One workable shape has three steps. The full prompt and response stay for a short debugging window. Then the text goes, and the user, tokens, cost, latency and outcome stay for analysis. In the end the record is deleted, and an audit log notes each step. [`governed_stores.py`](codebox) drops the text after 30 days and the record after 180 (illustrative). The vault entry goes with the text, so no value outlives the prompt it belongs to.

Let the store enforce this, with a scheduled job or a lifecycle policy. A clean-up that somebody has to remember will be forgotten.

### Where?

Some rules limit where personal data may be processed and stored, and your model provider processes every prompt. (All provider pages in this section were consulted on 24 December 2026.)

- **Anthropic** separates two settings (["Data residency"](https://platform.claude.com/docs/en/manage-claude/data-residency)). `inference_geo` says where the model runs: `"global"`, the default, or `"us"`. The workspace geography says where data is stored, and `"us"` is the only choice. US-only inference costs 1.1 times the standard rate for all tokens on Claude 4.6 and later models, which includes all three of our running models.
- **OpenAI** lets eligible organisations choose a region for each project, after contact with its sales team (["Data residency"](https://developers.openai.com/api/docs/guides/data-residency.md)). Requests then go to a regional address such as `eu.api.openai.com`. Some regions only store data and do not process it there. Models released since 5 March 2026 cost 10% more there.

Check such a setting against your data-processing agreement with the provider.

### What does the provider keep?

By default, Anthropic deletes the inputs and outputs of its application programming interface (API) within 30 days, [with some exceptions](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data). OpenAI keeps logs for abuse monitoring for up to 30 days (["Data controls in the OpenAI platform"](https://developers.openai.com/api/docs/guides/your-data)). Neither trains its models on API data by default ([Anthropic's statement](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training)).

**Zero data retention** (ZDR) goes further. Under what Anthropic now calls Legacy ZDR (a newer form is in beta), it "does not store customer prompts or responses at rest after the API response is returned", with exceptions for law and misuse (["API and data retention"](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention)). OpenAI's version keeps customer content out of the abuse logs. ZDR has limits:

- **You have to ask.** Both grant it on request, and Anthropic enables it for each organisation separately.
- **It leaves out features that have to store something.** At Anthropic these include the Batch API (29 days), the Files API (until you delete the file or it expires) and code execution (up to 30 days), which the newest web search tools use by default. At OpenAI they include `/v1/files`, `/v1/batches`, `/v1/vector_stores` and `/v1/conversations`.
- **It depends on the model.** Claude Opus 5.6 requires 30-day retention unless your organisation qualifies for an exception. Otherwise the request returns an error. Claude Sonnet 5.6 and Haiku 5.5 are not on that list.
- **Some content is kept anyway.** Anthropic may keep data where the law requires it, and flagged content for up to 2 years. OpenAI keeps images that its child-safety scan flags.

Prompt caching, compaction on the server, and the memory tool, which stores its files on your side, are eligible at Anthropic.

> **Watch out.** ZDR says nothing about your own stores. If you switch it on and log every full prompt yourself, you have moved the problem from the provider's systems to yours, and not solved it.

---

## 5. Memory governance: consent, persistence, and the right to be forgotten

### What may be remembered

The GDPR lists special categories of data, among them health, ethnic origin, political opinions, religious beliefs and sexual orientation. Processing them is prohibited unless an exception applies, such as explicit consent (Article 9). And children "merit specific protection" (recital 38), so a real camp platform would ask counsel about both.

Memory is written in order to stay, so it needs a write gate. A sound default is an allow-list. Practical preferences may be stored. Special-category content is refused unless the person has opted in. The gate can tell the two apart if each row carries a **sensitivity label**, which [post 16](ctx-016), Section 3, allows next to the nine fields of [post 08](ctx-008). The trust tag of [post 23](ctx-023) (`system`, `user` or `external`) says who wrote the row. The label says what is in it.

Ordinary personal data needs a reason as well. Article 6 lists six lawful bases, and consent is only one of them. So each row records its basis, and if nobody can name one, the row is not kept. Our gate runs after the one of [post 08](ctx-008), which already refuses secrets, tool results and rows without a source.

<details>
<summary>Show the gate in code</summary>

```python
CONSENT = {("u-017", "health"): False, ("u-104", "health"): True}     # recorded opt-ins, by person and category


def check_memory_write(row: dict) -> str | None:
    """Return why the write is refused, or None. Runs after post 08's gate."""
    if row["sensitivity"] == "special" and not CONSENT.get((row["subject"], row["category"]), False):
        return f"special-category ({row['category']}) with no recorded opt-in"
    if not row.get("basis"):
        return "no lawful basis recorded"
    return None
```

</details>

Of five candidates, it refuses two: a preference without a basis, and a diabetes diagnosis whose row says "consent", because the register of opt-ins has none.

### Forgetting somebody

A person can ask you to erase their personal data "without undue delay", if one of the grounds in Article 17 applies, for example that consent was withdrawn or the data is no longer needed. There are exceptions, such as legal claims. You normally have one month to say what you did (Article 12(3)), so build the procedure before the first request.

Our script holds the data of two shops that use the same support product. Priya Raman, customer `u-017` of shop A, wants to be forgotten. The traces hold only placeholders, and each records which user made the call.

> **Predict first.** A developer deletes every trace whose user is `u-017`. Which copy of Priya's data stays in the trace store?
>
> - **A.** None, because every trace records its user.
> - **B.** The call of a colleague who asked for a summary of Priya's ticket.
> - **C.** Her calls from more than 30 days ago, whose prompts have been dropped.

<details>
<summary>Check your prediction</summary>

**B.** The user of that call is the colleague, and the person in it is Priya. Her ticket came in through layer 04 or 05. Answer C fails because the trace keeps its user field when the prompt goes, so the search finds it. How do you find the colleague's call, if its text says only `<PERSON_1>`? Through the vault: it lists for each call which names were replaced. Search the prompts as well, because a name that the gate missed still stands there. Our script matches exact values. It misses "Ms Raman", and a document that names her without listing her. Without the tenant it would also erase a namesake at the other shop. Let a person check the hits.

</details>

So an erasure is a **fan-out**: one request goes to every store, and each store needs its own way to find the person. The manifest of [post 08](ctx-008), Section 5, for example, lists the chunks of every document.

![One erasure request for u-017 fans out to seven stores and the provider. Before: 14 copies. A memory-only deletion leaves 12, in documents, chunks, cached answers, traces, vault entries and test cases. After the fan-out none are left; the provider's copy follows its retention terms.](diagrams/03-erasure-fan-out.svg)

*If the deletion stops at the memory store, a search still finds the customer's ticket.*

Delete the two memory rows, and twelve copies stay. Two kinds are easy to forget, because nobody thinks of them as customer data. An **answer cache** stores finished sentences about Priya. A **test case**, made from a trace for the replays of [post 22](ctx-022), holds her real address, since a replay needs what the model saw. That was Juno's nightly test. Cold memory rows belong on the list as well ([post 16](ctx-016), Section 8).

The terms of Section 4 decide when the provider's copy goes, and your answer to the person should say so.

<details>
<summary>Show the script's output for memory, retention and erasure</summary>

```text
memory write gate:
  mem-01 u-017 preference written
  mem-02 u-017 account    written
  mem-03 u-017 health     refused, special-category (health) with no recorded opt-in
  mem-04 u-104 health     written
  mem-05 u-023 preference refused, no lawful basis recorded
```

```text
retention on 2026-10-13 (illustrative: full text 30 days, 180 days in all):
  7 traces -> 4 with the prompt, 2 without, 1 deleted

erasure request r-01 for u-017 (Priya Raman), tenant-a:
  store           before  memory only  fan-out
  memory rows          2            0        0
  documents            2            2        0
  chunks               3            3        0
  cached answers       1            1        0
  traces               3            3        0
  vault entries        2            2        0
  test cases           1            1        0
  all copies          14           12        0
  provider        outside this process: the provider's retention terms apply
  traces found by user: t-01, t-02; found only through the vault: t-07
  query "Priya Raman duplicate card charge refund":
    before: doc-a2-c1, doc-a3-c1, doc-a1-c2
    after:  doc-a1-c2, doc-a4-c1, doc-a1-c1
audit log:
  2026-10-13 retention: dropped the prompt of t-02 (age 45 days)
  2026-10-13 retention: dropped the prompt of t-05 (age 95 days)
  2026-10-13 retention: deleted t-06 (age 200 days)
  2026-10-13 erasure r-01: 2 memory rows
  2026-10-13 erasure r-01: 2 documents
  2026-10-13 erasure r-01: 3 chunks
  2026-10-13 erasure r-01: 1 cached answers
  2026-10-13 erasure r-01: 3 traces
  2026-10-13 erasure r-01: 2 vault entries
  2026-10-13 erasure r-01: 1 test cases
gate: pass
```

</details>

> **Watch out.** An audit log can keep the very name that you were asked to erase: "deleted all data of Priya Raman". Ours writes the number of the request, and how much was removed from which store. It still shows that the work was done.

The memory revocation of [post 23](ctx-023) looks similar, but it deletes softly, so that an attack can be studied. For an erasure, a row that is only hidden is still a row that you hold.

---

## 6. Tenant isolation in multi-tenant RAG and memory

So far each copy at least stayed with the company that was meant to have it. A **tenant** is one customer organisation on a shared system: a shop, or one camp on a booking platform. To show one tenant's data to another may be the most damaging mistake in such a product, and it happens when the context is assembled. [Post 25](ctx-025), Section 5, counts data per tenant among the reasons for retrieval. But retrieval is also where it can leak.

> **Predict first.** Both shops of our script share one index. A customer of shop B asks five ordinary questions, such as "How do I close my account?" None of them mentions shop A. We rank all chunks and pack the best three, with no filter. How many of the five packs contain text of shop A?
>
> - **A.** All five
> - **B.** Two or three, where the shops have similar documents
> - **C.** None, because shop B's own documents fit shop B's questions better

<details>
<summary>Check your prediction</summary>

**A.** All five, and the best hit for the first question is Priya Raman's ticket. Similarity knows nothing about who owns a text. Two shops that sell to the public have refunds and accounts in common, so their documents compete for the same places. Real corpora differ, and yours may leak less often. One leak is enough.

</details>

![A tenant B question ranked over the whole shared store packs tenant A's chunks first; filtered to tenant B before ranking, the pack holds only tenant B's own chunks.](diagrams/04-filter-then-rank.svg)

*With the filter in front, the other shop's chunks are no candidates at all.*

The defence is code, and not a sentence that asks the model to ignore what it should never have been shown.

**Filter first, then rank.** Every search carries the tenant, and only that tenant's chunks can be candidates:

```python
def retrieve(chunks, index, query: str, *, tenant_id: str, k: int = 3) -> list[dict]:
    """Filter by tenant first, then rank. tenant_id has no default, so a call without it fails closed."""
    by_id = {c["id"]: c for c in chunks if c["tenant"] == tenant_id}          # 1. the scope filter
    scores = {}
    for w in words(query):
        for cid in index.get(w, ()):
            if cid in by_id:
                scores[cid] = scores.get(cid, 0) + 1
    ranked = sorted(scores, key=lambda cid: (-scores[cid], cid))[:k]         # 2. rank only what is in scope
    return [by_id[cid] for cid in ranked]
```

Note that `tenant_id` has no default. A developer who forgets it gets an error, and no quiet search through everything. The call **fails closed**.

> **Watch out.** Filtering after ranking looks like the same thing, and it leaks nothing. But the other tenant's chunks have already used up the places. The pack arrives short or empty, and the assistant tells the customer that there is no refund policy.

**Separate the most sensitive tenants.** An index or namespace of their own removes this kind of mistake, and costs more to run. A shared index with a filter is cheaper, and leaks if the filter is ever dropped, so treat the filter as a security control and test it like one.

**Scope by user as well.** The tenant filter still hands shop B's customer the ticket of Lucy Hart, another customer of shop B. Tickets and memory rows about a person need a second filter, on who may read them.

**Test the boundary.** A **leak test** gives tenant A something distinctive, runs tenant B's questions, and fails if anything of A appears. With the filter, ours finds nothing of A in five packs. Put it into the evaluation suite of [post 20](ctx-020), so that it runs on every change.

<details>
<summary>Show the script's output for the leak test</summary>

```text
cross-tenant leak test: 5 tenant-b queries, top 3, store shared with tenant-a
  rank, no tenant filter:  5 of 5 packs hold tenant-a chunks
  filter, then rank:       0 of 5 packs hold tenant-a chunks
  first query, unscoped, rank 1: doc-a2-c1 (tenant-a), "Ticket 4410: Priya Raman reported a dupl..."
  retrieve() with no tenant_id: refused (TypeError), the call fails closed
```

</details>

---

## 7. A governance checklist

Ask these before you ship, and again on a schedule. A line without an owner is the next thing to fix.

- **Data map:** what is the most sensitive thing that each channel can bring in?
- **Detection:** what share of real cases does the gate catch, measured on our own data?
- **Redaction:** which fields are replaced in the window, which in the traces, and in the answers?
- **Retention:** which rule deletes from each store, and where is it recorded?
- **Residency and ZDR:** what does the contract say, and which features and models that we use fall outside it?
- **Memory:** on what basis is each personal row held, and where is the opt-in for special categories?
- **Erasure:** when did we last test the fan-out, and what did it miss?
- **Isolation:** does a search without a tenant fail, and when did the leak test last run?
- **Access:** may everyone who reads traces also read the conversations behind them, and who can open the vault?

---

## 8. Make it run

Both scripts, [`pii_gate.py`](codebox) and [`governed_stores.py`](codebox), are in the code panel. They use no model and no network, and every person in them is invented. They show that a mechanism works on data made for it, and not how much a detector misses or how often a real index would leak.

---

## Case file: Lakeside, Hill Farm and a peanut

Back to the booking platform, which is invented, like the families on it. Eleven camps use it, and each is a tenant. You have been asked to approve the assistant for next summer.

A parent writes: "Juno has a severe peanut allergy and carries two pens. My sister Mara Lind collects her on Fridays. We are at 020 7946 0311." The assistant turns such messages into a note for the cook at Lakeside.

> **Case question 1.** What should the model receive for this task?
>
> - **A.** Placeholders for the names and the allergy, because both are personal and one is about health
> - **B.** The child's name, the allergy and the pens, without the aunt and the phone number
> - **C.** The whole message, because with an allergy nothing should be held back

<details>
<summary>Check your answer</summary>

**B.** Ask what the task needs. A note that says "`<PERSON_1>` has `<HEALTH_1>`" protects Juno's privacy and not Juno. The cook has no use for the aunt or the phone number. Answer C feels safe, but each extra fact ends up in one more prompt and one more note, and makes nobody safer. The trace of this call gets placeholders whatever the window gets. For the allergy, that takes the form field or the classifier. If the allergy comes from a form field, the code can pick it out without guessing.

</details>

In August Juno goes to a second camp, Hill Farm. The parent fills in the booking and leaves the allergy field empty, thinking that "the app knows". A colleague is alarmed: "The tenant filter could have killed a child. Let us lift it for allergies."

> **Case question 2.** What do you do?
>
> - **A.** Lift the filter for rows labelled as allergies, because health comes before tidy tenancy.
> - **B.** Keep the filter, and add a rule to the prompt that says camps may share allergies in an emergency.
> - **C.** Keep the filter, and do not accept a booking until the parent has answered the allergy question.

<details>
<summary>Check your answer</summary>

**C.** The colleague is right about the danger and wrong about the cure. With A, every camp's search can bring up the allergies of children it has never met, and Hill Farm would still depend on a search finding the right row. B changes nothing, since the model never receives what the filter holds back. Today, ring every parent whose allergy field is empty, Juno's first. From now on an empty field is no answer: the parent must write the allergy or tick "none". The form may show the parent their own earlier answer. Hill Farm sees nothing until the parent confirms it, and then the row is Hill Farm's own, with a basis and a recorded opt-in.

</details>

In September the family asked to be erased, and the first deletion missed the nightly test. Now the fan-out finds it. A developer objects: it is the only test that has ever caught the assistant forgetting an allergy.

> **Case question 3.** What happens to the test?
>
> - **A.** Write a new one about an invented child, with other details, and show that the old faulty version fails on it. Then delete the original.
> - **B.** Replace the name by "Child A" and keep the rest, because a test without a name is no longer about Juno.
> - **C.** Keep it as it is, because it protects other children, and note the reason in the audit log.

<details>
<summary>Check your answer</summary>

**A.** The test needs an allergy that must not get lost. It does not need this child. B changes one name. The aunt's name and the phone number are still there. Even without them, a peanut allergy, two pens and an aunt on Fridays, at Lakeside in July, may well point to one child. C is a good purpose that can be reached without Juno's data, so it is no reason to keep them. Check that the new test fails on the old version, or you have swapped a working alarm for a silent one.

</details>

<details>
<summary>Close the case</summary>

Approve the assistant on three conditions. The kitchen note is made from the fields that a cook needs, while the traces hold placeholders. The allergy question is asked at every booking, and the tenant filter has no exceptions. And test cases are written about invented people from the start, so that next September's erasure finds none. Whether the camp must keep some record of its own, such as an accident report, is for counsel to say, and not for the developer who runs the fan-out.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Redacting the window and logging the raw prompt, or the answer, somewhere else.
2. Masking every value everywhere, until the assistant can do nothing and the traces explain nothing.
3. Reading "zero data retention" as if it covered every feature, every model and your own stores.
4. Erasing the memory rows and leaving the traces, the cache and the tests.
5. Trusting similarity, or a sentence in the prompt, to keep tenants apart.

---

## Further reading

- European Union, ["General Data Protection Regulation"](https://gdpr-info.eu/) (Regulation (EU) 2016/679): Articles 5, 6, 9, 12 and 17, and recital 38.
- NIST (National Institute of Standards and Technology), ["AI 600-1: Artificial Intelligence Risk Management Framework: Generative Artificial Intelligence Profile"](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) (July 2024): lists data privacy among the risks.
- OWASP (Open Worldwide Application Security Project), ["Top 10 for LLM Applications"](https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/), 2026 edition: LLM02, Sensitive Information Disclosure. Its [project page](https://owasp.org/www-project-top-10-for-large-language-model-applications/) links the earlier editions.
- [Presidio documentation](https://presidio.dataprivacystack.org/), with its list of [supported entities](https://presidio.dataprivacystack.org/supported_entities/).
- Anthropic, ["API and data retention"](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention), ["Data residency"](https://platform.claude.com/docs/en/manage-claude/data-residency) and ["How long do you store my organization's data?"](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data), and OpenAI, ["Data controls in the OpenAI platform"](https://developers.openai.com/api/docs/guides/your-data) and ["Data residency"](https://developers.openai.com/api/docs/guides/data-residency.md) (all consulted 24 December 2026).

---

## What to read next

- **[Post 25 - Long context vs. RAG: a decision framework](ctx-025):** when to load a whole corpus and when to retrieve from it.
- **[Post 16 - Memory systems](ctx-016):** the store whose rows we have labelled, gated and erased here.
