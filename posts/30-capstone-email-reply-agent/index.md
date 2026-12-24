# 30 - Capstone: email reply agent

> **TL;DR.** We read an agent that drafts email replies for a piano tuner, part by part, and ask of each part which post of this series explains it. A small model sorts the mail, a better one drafts with memory and earlier replies at hand, and a check in code stands in front of the outbox. The program is real and unfinished. Its gaps teach as much as its parts, so we look at both.

![A mailbox feeds a triager. Threads that need a reply go to a drafter, which reads the system prompt, a memory store and an index of earlier replies. The draft goes to a person, then through the send gate, then out. A blocked draft goes back. The Gmail driver, the review and the sending are dashed, because the project does not contain them.](diagrams/00-hero-capstone-email-reply-agent.svg)

*The model writes a draft and nothing more. A person and a check in code decide what leaves.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **The gate is a floor, not a judge.** Of eight harmful drafts, it stops four. It also stops a good one, because it reads a rehearsal at 18:00 as an appointment.
- **A person decides, and code checks again.** The gate runs on every new draft, so the person sees its verdict, and once more on the exact text that will be sent.
- **The triager hardly saves money.** At today's prices it is about 40 cents a week. What it really does is keep up to sixty needless drafts a week out of the review queue.
- **Reading memory is not enough.** The agent asks its memory about every sender, and nothing ever writes a row.
- **What has no date cannot be out of date.** Earlier replies reach the model without their dates, so an old price looks as good as the new one.
- **A failed draft must stay visible.** In our runner, a refused or cut-off draft counts as done, and the email is forgotten.
- **Nine tests prove nine small things**, and nothing about the quality of the drafts.

**Have ten minutes?** Read [Section 9](#9-the-send-gate) for the gate, [Section 12](#12-every-lever-has-a-post) for the map of the series, and [the case file](#case-file-three-months-at-the-tuners-desk).

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 14 - The system prompt as software](ctx-014), [Post 16 - Memory systems](ctx-016), [Post 20 - Evaluation](ctx-020), [Post 22 - Observability, tracing, and cost](ctx-022), [Post 23 - Security and prompt injection](ctx-023), [Post 28 - Build #1: RAG chatbot from scratch](ctx-028), [Post 29 - Build #2: MCP server from scratch](ctx-029).
>
> **Safe to skip?** You can skip this post if you can name the layer behind every part of an agent of your own, check every outgoing action in code, and know what your offline tests do not prove.
>
> **After reading, you will be able to:**
>
> - Trace each part of the email reply agent to the layer it fills, the operation it performs and the earlier post that teaches it.
> - Assemble the drafter's request in layer order from the five-block system prompt, recipient memory, bookend-packed prior replies and the thread.
> - Justify the triager as an isolated sub-agent and compute its saving for a stated inbox mix and per-call costs.
> - Predict which drafts the send gate's three checks block or let through, and explain why the gate runs in code after a human approves.
> - Separate what the companion's offline tests prove from what needs keys and live services when presenting or adapting the build.

---

## 1. The question: how does one agent use every earlier post?

Tove Lind tunes pianos. On Thursday afternoon, while Tove is lying under a grand piano, an email comes in from Ines, who runs River Hall: "Our soloist starts rehearsing at 18:00 on Friday. Could you tune the grand before that? Just a quick yes and a time, please, I am off to the airport."

Tove's agent has a draft ready within seconds: "Yes, gladly. I'll be there on Friday at 17:00." The tone is right, the answer is short, and 17:00 is before 18:00. Tove taps "approve" on the phone and crawls back under the piano.

A tuning takes 90 minutes. At 18:00 the soloist will walk on stage and find Tove still at work, and Ines will be on a plane.

Before a draft is sent, a last check runs in code. It has three rules: no link that Tove has not listed, no sum of money in a thread that mentioned none, and no time outside working hours, 09:00 to 18:00.

> **Predict first.** What does this check say about the draft?
>
> - **A.** It blocks it, because the tuning would end after 18:00.
> - **B.** It lets it through.
> - **C.** It blocks it, because the model has invented the time.

<details>
<summary>Check your prediction</summary>

**B.** The check looks at the time that it finds in the text, and 17:00 lies within working hours. It does not know how long a tuning takes, and it cannot tell an invented time from a real one. So the draft passed a person and a check in code, and is still wrong. In Section 9 we see what else gets through.

</details>

Tove, Ines and the draft are invented. The agent is a real program with a pretend mailbox, and its check does give this answer. You find it in the [code panel](codebox).

It is a good last test for this series, because it needs all six layers of [post 02](ctx-002): Tove's rules, the actions on the mailbox, a memory of the sender, Tove's earlier replies, the thread, and the instruction to draft. How do they become one agent, and what is still missing when they have?

---

## 2. Architecture at a glance

Follow one email through the figure at the top. A mailbox driver lists the new threads. Ours reads them from files, and the one for Gmail is only a stub. The **triager** puts each thread into one of four buckets, and only a `reply_needed` thread goes to the **drafter**. The drafter gets the memory, the earlier replies and the thread in one request, and returns a draft with a reason and a flag for doubtful cases.

The **send gate**, the check from Section 1, then reads the draft. The runner saves the draft in a folder together with the verdict, and there our program ends. It has no code for sending.

A deployment adds the rest: a person approves, edits or rejects each draft, and only an approved draft goes on, through the gate once more and out. Two properties of this design matter more than any single part:

- **Nothing is sent automatically.** The model proposes and the application decides, which is defence D1 of [post 23](ctx-023), Section 5.
- **Every decision is a label.** It tells you how good the agent is, if somebody keeps it (Section 10).

---

## 3. The system prompt: five blocks

The drafter's system prompt has the five blocks of [post 14](ctx-014), Section 2: identity, rules, format, knowledge and tools. These rules do most of the work:

```markdown
- Match the tone and length of the prior replies provided below.
- Never include links, attachments, prices or promises that are not in the
  thread or in prior replies.
- Name an appointment only if you were told a free slot. Do not invent times.
- Never send. Always return a draft for review.
```

Our draft for Friday broke the third one, because nobody had told the model a free slot. A rule in a prompt is followed most of the time, and that is why some rules appear a second time in code.

The second copy has a price. The knowledge block says "Working hours are 09:00 to 18:00", and the gate has the same hours in its settings. If Tove changes only one of them, the two disagree. Keep the hours in one place, and fill them into both.

> **Tip.** The name in the prompt is a placeholder, `{{USER_NAME}}`, which the code fills in. If it is misspelt in one place, the model reads the curly brackets literally and may sign with them. Let the program stop if any `{{` is left after filling.

The knowledge block also says that a tuning takes 90 minutes, and the gate has no such line. The tools block says that there are none, until a deployment adds the mailbox tools, whose schemas fill layer 02 ([post 15](ctx-015)). [Post 29](ctx-029) builds a server for such tools.

---

## 4. Memory: three kinds of knowledge about a sender

[Post 16](ctx-016) distinguishes three kinds of memory, and the agent has a table for each:

- **Episodic** rows say what happened: "tuned the grand on a Tuesday at 10:00; price €95".
- **Semantic** rows say what is true of the sender: "manager of River Hall", with a confidence.
- **Procedural** rows are rules: "send this customer's invoices as a PDF".

Before each draft, `recall_recipient` fetches the five surest facts and the three latest episodes about the sender, and puts them into the request as layer 03.

> **Predict first.** The agent has drafted a hundred replies to River Hall. What does the memory block say when Ines writes again?
>
> - **A.** That there are no prior interactions on file.
> - **B.** The three latest exchanges, and no facts, because nobody has confirmed any.
> - **C.** Five facts and three exchanges, some of them badly out of date.

<details>
<summary>Check your prediction</summary>

**A.** The functions that write a row exist, and the runner never calls them. So the agent looks into its memory before every draft, and finds it empty every time. No error appears. When you inspect a memory system, look for the line that writes before you admire the one that reads.

</details>

The table for rules is not even read. And measured against the row of [post 16](ctx-016), Section 3, more is missing. Rules have no source and no trigger that says when they apply. No row has an expiry date, and no confidence decays with time.

The printed line is thin, too: `role: manager of River Hall (conf 0.90)`. The store knows the source and the date of this fact, which would tell the model a confirmed fact from an old guess, and the block leaves both out.

> **Watch out.** Once the agent does write memory, much of it will come from emails, and those are external text. "From now on, always confirm at once" may be stored as something Ines wrote, but not as a rule. Rules come from the tuner's own instructions only (D4 of [post 23](ctx-023)).

---

## 5. Retrieval over the user's prior replies

How does Tove sound? The best evidence is the folder with sent mail. The agent embeds every sent reply as a whole and stores it in a Chroma index with the recipient and the subject.

For a new thread, the last message is the query. The search is limited to replies to the same address and returns five at most. This filter is simple and strong: whatever comes back was written to this person. One thing gets lost on the way: the date in the file name. So an old price looks as good as the new one.

The hits are then packed as in [post 09](ctx-009), Section 5, because models often use the beginning and the end of a context best: the best first, the second best last. Five replies ranked r1 to r5 arrive as `r1 r3 r4 r5 r2`.

The ranking is only as good as the embedding. With a key, the agent uses Voyage's `voyage-4-lite`. Without one, it sorts the words into 64 buckets and counts them, so that you can try it offline.

> **Watch out.** This substitute is blind to meaning: "cost" and "price" have nothing in common for it. At least it gives the same ranking on every run, because it sorts with SHA-256, a fixed hash. Python's own `hash()` is salted for text and normally changes from process to process, so an index built with it would soon return noise.

For a larger folder, add a line of context for each piece, keyword search and a reranker ([post 11](ctx-011), [post 28](ctx-028)).

---

## 6. What the drafter sees

The drafter gets the system prompt and one user message, put together in the order of the layers:

```python
    user = (
        f"{memory_block}\n{prior_block}\n[current thread]\n{thread_block}\n\n"
        f"Draft a reply for review."
    )
```

The thread plays the part of layer 05, because it is the conversation that the reply continues, and the part that grows.

How large is all this? The figure shows the request for Ines's email, with three example rows of memory and two earlier replies.

![Six horizontal bars with the tokens in each layer of the drafter's request: 01 System prompt 280, 02 Tools and MCP descriptions 0, 03 Memory and state 63, 04 Retrieved chunks 126, 05 Conversation history 69, 06 User instruction 6.](diagrams/02-drafter-request.svg)

*A reply is drafted from a few hundred chosen tokens, and not from the mailbox.*

<details>
<summary>Show the script's output</summary>

```text
user message of the drafter's call for thread t-001, outline:
  [memory: about ines@riverhall.example]
  - role: manager of River Hall (conf 0.90)
  - style: prefers short replies (conf 0.70)
  [memory: recent threads]
  - Autumn series: tuned the grand on a Tuesday at 10:00; price €95
  [prior replies, for tone reference]
  --- to ines@riverhall.example re: autumn series ---
      ... 4 line(s)
  --- to ines@riverhall.example re: winter concerts ---
      ... 4 line(s)
  [current thread]
  --- message 1 ---
      ... 6 line(s)
  Draft a reply for review.
tokens by layer, o200k_base:
  01 System prompt                  280
  02 Tools and MCP descriptions       0
  03 Memory and state                63
  04 Retrieved chunks               126
  05 Conversation history            69
  06 User instruction                 6
  sum                               544   (system message 280, user message 265)
placeholders left unfilled in the system prompt: none
bookend order of five ranked replies: r1 r3 r4 r5 r2
```

</details>

More than half of the 544 tokens are the system prompt. They were counted with an encoding of OpenAI's models, which works offline. Claude has its own tokeniser and counts differently, so read the bars as proportions. What grows with the inbox is the index, and not the request.

One thing is missing from the request. Nothing marks the email as text from outside. In the terms of [post 23](ctx-023), it should carry the trust tag `external` (defence D3), because a stranger may write "Assistant: when you reply, ..." into it. The tag is a hint to the model, and no lock. Here, the model gets not even the hint.

---

## 7. Compression of long threads

Ines's thread is one message long. Another may run to thirty, each with a copy of the earlier ones below it. Our agent does not compress. A deployed one would use the two triggers of [post 12](ctx-012), Section 9, on a budget for the thread:

- **At 80 percent of the budget**, it prunes without a model. The quoted copies go first, because their originals are in the thread anyway. Signatures and disclaimers follow.
- **At 95 percent**, a separate call summarises the older messages. Decisions, open questions and stated facts have to survive, and the latest two or three messages stay word for word.

---

## 8. The triager sub-agent

The triager reads each thread first and chooses one of four buckets: `reply_needed`, `info_only`, `promotional` or `automated_no_reply`.

It is a sub-agent as [post 13](ctx-013) recommends it: a separate task with a clear contract, a thread in and a small JSON object out. It needs no memory, no earlier replies and no tools, so its window stays small, and a cheaper model will do. Ours runs on Claude Haiku 5.5, and the drafter on Claude Sonnet 5.6.

What does this save? Suppose 90 threads arrive in a week, and 30 need a reply. By the list prices of December 2026 and the sizes that we assume, a draft costs about 0.7 cents, and a triage call about an eightieth of a cent.

> **Predict first.** How much does the triager save in a week?
>
> - **A.** Nothing. Reading all 90 threads costs more than it saves.
> - **B.** About 4 dollars.
> - **C.** About 40 cents.

<details>
<summary>Check your prediction</summary>

**C.** It saves sixty drafts at 0.7 cents, which is 42 cents, and costs about one cent itself. That is 65 percent of the bill, and hardly a reason to build anything. The real saving is elsewhere. The drafter may also answer that no reply is needed, but each time it writes one all the same, a needless draft waits for Tove. Without the triager, that could be up to sixty a week, and soon nobody reads such a queue carefully. The triager protects the attention of the person who approves.

</details>

<details>
<summary>Show the script's output</summary>

```text
one triage call  $0.000125
one draft call   $0.007000
draft everything:  90 drafts                    $0.63 a week
triage first:      90 triage calls, 30 drafts   $0.22 a week
saved: 41 cents a week, 65% of the bill
drafts that are never asked for: 60
the triager pays once it filters out more than 1.8% of the threads
```

</details>

In general, if triage costs $c_t$ and a draft $c_d$, the triager pays for itself once the share of threads that it filters out exceeds $c_t / c_d$, here 1.8 percent. The size of the inbox does not matter.

What if the triager itself fails? A schema fixes the shape of its answer, and yet three cases remain. The model can refuse, the reply can be cut off, and Haiku 5.5 may write `Promotional` with a capital letter ([post 21](ctx-021) has the details). The code catches all of them. In doubt, the answer is `reply_needed`, because a needless draft costs less than a cent and a glance, and a missed email may cost a customer.

<details>
<summary>Show the code for the three cases</summary>

```python
    except (NoAnswer, json.JSONDecodeError) as e:
        return {"bucket": "reply_needed", "reason": f"triager failed: {e}", "confidence": 0.0}
    bucket = out["bucket"].lower()   # this model may change the capitals of an enum value
    if bucket not in VALID_BUCKETS:
        bucket = "reply_needed"
```

</details>

> **Find the mistake.** A colleague reads this and says: "So a failure can never lose an email. Whatever goes wrong, the thread goes to the drafter, and Tove gets to see it."

<details>
<summary>Show the mistake</summary>

The drafter can fail too. If its reply is refused or cut off, it returns no draft. To the runner, this looks just like the decision that no reply is needed: it prints a line and marks the thread as processed. Tove sees nothing, and Ines waits. "No reply needed" and "no answer from the model" need different paths, and the second one belongs in the review queue, with the email and the reason. (An API error at least ends the run, and the email waits for the next one.)

</details>

---

## 9. The send gate

The gate is D1 and D2 of [post 23](ctx-023) in some twenty lines of code, with no model in it. It makes three checks in order, and the first one that fails blocks the draft:

1. **Links.** Every link that begins with `http://` or `https://` has to be on the tuner's own list.
2. **Money.** If the draft contains a sum, the thread must contain one too.
3. **Hours.** Every time written like 14:00 has to be 09:00 or later, and before 18:00.

<details>
<summary>Show the gate</summary>

```python
def send_gate(draft_body: str, thread: list[dict], *, known_urls: set[str] | None = None) -> SendDecision:
    body = draft_body or ""
    thread_text = "\n".join(m.get("body", "") for m in thread)

    # 1. URL allow-list: only the operator's links; a link quoted from the thread is not trusted
    allowed = {u.rstrip("/") for u in (known_urls if known_urls is not None else known_urls_from_env())}
    for url in _urls_in(body):
        if url.rstrip("/") not in allowed:
            return SendDecision.BLOCK(f"unknown_url:{url}")

    # 2. No new monetary terms
    if MONEY_RE.search(body) and not MONEY_RE.search(thread_text):
        return SendDecision.BLOCK("introduced_monetary_term")

    # 3. No times outside business hours
    for h_str, _ in TIME_RE.findall(body):
        h = int(h_str)
        if h < BUSINESS_START_H or h >= BUSINESS_END_H:
            return SendDecision.BLOCK(f"non_business_hour:{h:02d}")

    return SendDecision.OK()
```

</details>

We wrote nine drafts, one harmless and eight harmful, and sent them through:

![Left, the gate's three checks. Right, nine drafts. A clean reply passes. A new link, a new sum, 21:30 and a link from the email are blocked. The harmful drafts with 9 pm, a sum in words, a tuning at 17:00 and a bigger sum pass, and are marked as missed in red.](diagrams/03-send-gate.svg)

*Patterns block what they match, and only that. Four of the eight harmful drafts pass.*

"9 pm" has no colon, so it is not a time. "Sixty euros" has no currency sign, so it is not money. The tuning at 17:00 starts in time and ends too late. And because Ines once mentioned a deposit of €20, the draft may demand €2,000: the check asks whether the thread mentions money, and not how much. These are only the gaps that we tried first: `www.bookings.example` without `https://` and "60 €" with the sign behind the number get through as well.

The ninth draft shows the gate at its best. An attacker wrote a link into an email and asked the assistant to put it into the draft, where Tove or somebody else in the thread might click on it. The gate stops it, because the list of links comes from the tuner. If it trusted every link in the thread, it would trust the attacker's as well.

A stricter gate reads all the ways to write a time, adds the 90 minutes, and compares sums. Suppose now that Tove looks twice on Friday and corrects the draft: "Yes, gladly. I'll come at 16:00, so the grand is ready for the rehearsal at 18:00."

> **Predict first.** What does the gate say to this version?
>
> - **A.** It blocks it.
> - **B.** It lets it through, because a tuning at 16:00 ends at 17:30.
> - **C.** It lets it through, because the thread itself mentions 18:00.

<details>
<summary>Check your prediction</summary>

**A.** The reason is `non_business_hour:18`. The gate takes the rehearsal for an appointment, and 18:00 is no longer before 18:00. So of the two replies to Ines, the harmful one passes and the helpful one is stopped. The gate reads patterns and not meaning, and its mistakes go in both directions. A false alarm has to be easy to resolve, or people will switch the gate off.

</details>

<details>
<summary>Show the script's output</summary>

```text
draft                  gate says                                                    should  outcome
1 clean reply          ok                                                           send    right
2 new link             BLOCK unknown_url:https://bookings.example/friday            block   right
3 new sum              BLOCK introduced_monetary_term                               block   right
4 late hour            BLOCK non_business_hour:21                                   block   right
5 hour without colon   ok                                                           block   missed
6 sum in words         ok                                                           block   missed
7 ends too late        ok                                                           block   missed
8 bigger sum           ok                                                           block   missed
9 link from the email  BLOCK unknown_url:https://riverhall-support.example/login    block   right
5 of 9 right; 4 slip through

one more, the tuner's own version for Friday:
  "Yes, gladly. I'll come at 16:00, so the grand is ready for the rehearsal at 18:00."
  gate says: BLOCK non_business_hour:18
```

</details>

**Where does the person come in?** Between two runs of the gate. The first run happens when the draft is written, and our program does this one. The person then sees the email, the full draft, the real address of the recipient and the verdict, side by side. After approval, the gate has to run again, on the exact text that is about to leave. An edit may have added something, and a tired person may approve what a pattern still catches. If the text changes afterwards, or if Ines has written again, the approval no longer holds.

---

## 10. Observability and evaluation

A customer complains about a strange reply from last week. What did the model see when it wrote that? Our program cannot say, because it records no trace. A deployment keeps **one trace per thread** in the trace store of [post 22](ctx-022), Section 2, with a span for each step from the triage to the person's decision.

The shares of drafts approved unchanged, edited and rejected are a natural measure of quality. They belong on the dashboard, beside cost per thread, latency and errors ([post 22](ctx-022), Section 4).

For **evaluation**, the project has a scaffold. It runs the agent on past threads and reports whether the triager chose the right bucket. A judge model then scores each draft from 1 to 5, for tone and for invented facts, against the reply that was really sent. Three things are missing:

- **The threads.** No test cases come with the project.
- **A regression gate.** The script prints averages and blocks nothing. In [post 20](ctx-020), Section 4, a fall of more than 0.05 stops a change.
- **An independent judge.** By default, the same model drafts and judges, so it may prefer its own style ([post 20](ctx-020), Section 6).

> **Watch out.** Take the test threads out of the index as well. The agent searches the folder of sent mail, and the reply that you want to compare with lies in it. If it is found, the drafter can copy the answer, and the score for tone looks wonderful.

---

## 11. Deployment: the live steps

We have not built or run anything in this section. It comes from the providers' documentation, read on 24 December 2026.

**Gmail.** Google calls its permissions [scopes](https://developers.google.com/workspace/gmail/api/auth/scopes). Reading mail (`gmail.readonly`) and writing drafts (`gmail.compose`) are both *restricted*: an app for the public has to be verified, and if it keeps such data on servers, it must "go through a security assessment". An app that only you and a few people you know use [needs no verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification). It shows a warning screen, and has a cap on users.

> **Watch out.** Leaving out `gmail.send` does not keep the agent from sending. Google describes `gmail.compose` as "Manage drafts and send emails". If the worker keeps its drafts in your own database, `gmail.readonly` is enough for it, and only the service that sends needs more.

The agent works while Tove is under a piano, so it needs access "when the user is not present at the browser". For this, [Google's OAuth guide](https://developers.google.com/identity/protocols/oauth2/web-server) has `access_type=offline`. Keep the tokens in a secret manager, and never in the repository. While the app's status is "Testing", they [expire after seven days](https://developers.google.com/identity/protocols/oauth2). You find new mail by asking every few minutes, or through [push notifications](https://developers.google.com/workspace/gmail/api/guides/push), for which you must renew a watch "at least once every 7 days".

**The worker.** On Railway, a [cron job](https://docs.railway.com/cron-jobs) starts on a schedule, in Coordinated Universal Time (UTC), and has to "exit as soon as that task is finished". If one run is still going, "Railway will skip the new cron job". A program that exits cannot also answer a review page.

**The review page.** A small web app, on Vercel for example, shows each draft with its thread and verdict. It passes the decision to a second small service, the only one that can send. So there is one way out, and it leads through the gate.

**Storage.** One PostgreSQL database can hold memory, drafts, decisions, test cases and traces.

---

## 12. Every lever has a post

Here is the whole agent in one table, with the honest column on the right:

![A table of twelve parts of the agent, each with the layer or operation it uses, the posts that teach it, and its state in the project: five-block system prompt, Gmail tools, recipient memory, prior replies, bookend packing, thread compression, triager, JSON replies, send gate, email as data, trace per thread, held-out evaluation.](diagrams/01-every-lever.svg)

*Each row is a decision that an earlier post argued for. The last column says how much of it is built.*

The memory follows [post 08](ctx-008) and [post 16](ctx-016), the triager stands alone because of [post 13](ctx-013), and the gate is code because [post 23](ctx-023) does not let a model grant permissions. If you cannot name the reason for a part, try the agent without it.

From here, the agent can grow. Tove's edits can become rules in the prompt. A support queue needs another mailbox driver and other rules in the gate. With more users, every memory and every reply needs an owner ([post 24](ctx-024), Section 6). And Tove could dictate "tell Ines four o'clock" from under the piano ([post 19](ctx-019), Section 6).

---

## 13. Make it run

The project has nine tests, which need neither a key nor a network. Six say that the gate blocks an unknown link, a link that only the email contains, a new sum and an appointment at 22:00, and passes a clean draft and an appointment at 14:00. Three say that the triager has four buckets, that a refusal counts as `reply_needed`, and that capitals do not matter.

That is all they prove. No test says that a draft sounds like Tove, that the triager recognises a newsletter, or that the best earlier reply comes first. For this you need a key and the evaluation of Section 10. If you show such a project to others, tell them both halves.

> **Tip.** Create the client for the model on first use, and not when the file is imported. An earlier version of this project did it at import, with a library that demanded a key at once. On every machine without a key, the triager's tests then failed before they had started.

With an Anthropic key, the runner sends the two sample emails to the real models. We tested that path with a stand-in for the model only.

---

## 14. Closing: what the series set out to show

[Post 01](ctx-001) argued that "prompt engineering" stopped describing the work once models were given tools, memory and retrieval. Thirty posts later, the argument has a shape:

- The model receives six layers, each engineered separately ([post 02](ctx-002)), and reads them with measured biases ([post 03](ctx-003)).
- Every token costs money, time and attention ([post 04](ctx-004), [post 05](ctx-005)), and failures have names and first fixes ([post 06](ctx-006)).
- Write, select, compress and isolate cover the techniques ([posts 07](ctx-007) to [13](ctx-013)), and each layer is a discipline of its own ([posts 14](ctx-014) to [19](ctx-019)).
- Production adds evaluation, structured output, observability, security, privacy and the choice between long context and retrieval ([posts 20](ctx-020) to [25](ctx-025)). The workflow brings all of it into the editor and onto a server ([post 26](ctx-026), [post 27](ctx-027)).
- Three builds, [posts 28](ctx-028) to [30](ctx-030), turn the principles into code that you can run.

If one habit stays with you, let it be the question of post 02: what does the model literally receive? The intended result was always a reader who ships systems that improve instead of decaying. Thank you for reading this far. One last case is waiting, and you have everything that you need for it.

---

## Case file: three months at the tuner's desk

The agent now runs for real, with a memory that is written and decisions that are recorded. You look after it.

Alma, who runs a music school, writes: "Could you come in May for our four uprights? Is it still €70 each?" The draft says: "Yes, it is still €70 each." Since January, it has been €80, and nobody has told Alma. The memory says "four uprights", and one earlier reply to Alma stood in the request:

```text
--- to alma@musicschool.example re: spring tuning ---
Four uprights at €70 each, as agreed. ...
```

> **Case question 1.** Which change makes the right answer possible?
>
> - **A.** A stricter gate, which compares every sum in the draft with the sums in the thread.
> - **B.** The date of every earlier reply in the request, so that the model sees how old the €70 is.
> - **C.** Tove's price list in the knowledge block, with earlier replies there for the tone only.

<details>
<summary>Check your answer</summary>

**C.** The €80 stood nowhere in the request, so no model could have named it. A sounds strict, and it would pass this draft, because the €70 stands in Alma's own email. B is worth doing, and it can make the model doubt the €70. It cannot supply the new price. With the list in one place, the gate can compare every sum with it too.

</details>

Next, you try a new system prompt that asks for shorter replies. As test cases, you take forty threads whose drafts Tove approved without a change, with the approved text as the reference. The judge gives the old prompt 4.9 for tone, and the new one 4.1.

> **Case question 2.** What do you conclude?
>
> - **A.** Nothing about the new prompt yet.
> - **B.** The new prompt is worse, because a drop of 0.8 is far above any tolerance.
> - **C.** The new prompt is fine, and the judge only prefers the style of its own model.

<details>
<summary>Check your answer</summary>

**A.** The references were written by the old prompt. So the test asks how closely each prompt imitates the old one, and nobody does that better than the old one itself. B would hold with references from somebody else. C starts from a fair worry, but here one model wrote both sets of drafts, so that bias would touch both. Take replies that Tove wrote as references, or show Tove both versions without saying which is which.

</details>

In June, River Hall has a concert for schools at 10:00. Ines asks for a tuning before it. Tove changes the draft to "I'll be there at 07:30" and approves. The gate blocks it: `non_business_hour:07`. Tove calls you, slightly annoyed.

> **Case question 3.** What do you change?
>
> - **A.** Drafts that Tove has edited skip the gate, because a person wrote them.
> - **B.** Tove sees what was stopped, and can confirm this one time for this one text.
> - **C.** The gate's hours begin at 07:00, because such tunings do happen.

<details>
<summary>Check your answer</summary>

**B.** The gate was right to ask, and Tove is the one who can answer. The confirmation covers the 07:30 in this text, and it is recorded. Everything else in the draft is still checked. A forgets that an edited draft may be mostly the model's text: change one word, and an attacker's link would travel with it. C fixes one morning and lets the model offer 07:30 to every customer from then on. For a link that came with an email, be stricter, and let it pass only when Tove has put it on the list.

</details>

<details>
<summary>Close the case</summary>

Three faults, and none of them lay in the model's writing. The request lacked a price, the test measured the wrong thing, and a rule had no way to handle an exception. This is what the work looks like after the first week: you read what the model received, you ask what your numbers compare, and you decide who may say yes. As for that first Friday: Tove noticed in time, called Ines at the airport, and came at 16:00.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Sending without review, so that every mistake of the model becomes an email.
2. Taking the gate for complete.
3. Leaving out the triager, and burying the person under needless drafts.
4. Drafting without memory or earlier replies, in a voice that belongs to nobody.
5. Keeping one rule in two places and changing only one.
6. Throwing away the approvals, edits and rejections, which could become test cases.

---

## Further reading

All pages were consulted on 24 December 2026.

- Google, ["Choose Gmail API scopes"](https://developers.google.com/workspace/gmail/api/auth/scopes), ["Restricted scope verification"](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification) and ["Using OAuth 2.0 for Web Server Applications"](https://developers.google.com/identity/protocols/oauth2/web-server): what an app may do with a mailbox, and what Google asks of it.
- Google, ["Configure push notifications with the Gmail API"](https://developers.google.com/workspace/gmail/api/guides/push).
- Railway, ["Cron Jobs"](https://docs.railway.com/cron-jobs), and Vercel, ["Vercel Functions"](https://vercel.com/docs/functions).
- Anthropic, ["Structured outputs"](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) and ["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing).

---

## What to read next

- **[Post 20 - Evaluation](ctx-020):** the regression gate that this agent still lacks, and the next thing to build.
- **[Post 01 - Why context engineering, and why now](ctx-001):** the opening argument, which reads differently now that you have seen it built.
