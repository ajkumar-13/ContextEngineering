# 21 - Structured output and guardrails

> **TL;DR.** Your code wants a record, and a large language model (LLM) writes text. In this post we climb a ladder of ways to turn one into the other, look inside the strictest of them, and build a loop that repairs what still fails. Then we put checks between the finished record and the world, because a reply can pass every test of form and still be one that nobody should send.

![The response control loop: an invalid reply goes back to the model with its validation error, at most 3 attempts; a refusal, a cut-off reply or any other early stop leaves the loop; a valid record passes moderation, leak and PII checks and is sent, redacted or blocked.](diagrams/00-hero-response-control-loop.svg)

*The parser decides whether the reply is a record. The guardrails, on the right, decide whether that record may leave. PII is personally identifiable information, such as a name or a card number.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Four mechanisms, four promises.** A prompt instruction promises nothing, JSON mode promises valid JSON, a schema alone is best effort, and a strict schema fixes the shape.
- **A strict schema can hide a mistake.** In our toy decoder the model wants priority 7, only 1 to 5 are allowed, and the reply says 5. It parses, and it may be wrong.
- **Give the model a way to say "not there".** A required field that cannot be `null` invites an invented value.
- **Read the stop reason first.** A refusal or a cut-off reply is not a parse error, and asking again for "corrected JSON" does not help.
- **The retry loop levels the results, and strictness lowers the bill.** In our scripted example every mechanism ends at 97 of 100. The weakest needs 135 calls and the strictest 108.
- **Evaluation measures, a guardrail enforces.** A score from last week does not stop a bad reply today.

**Have ten minutes?** Read [Section 3](#3-constrained-decoding-step-by-step) for the mask, [Section 5](#5-the-failures-that-remain-and-the-retry-loop) for the loop, and [the case file](#case-file-the-day-before-valentines) for three decisions.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 15 - Tools and MCP](ctx-015), [Post 20 - Evaluation](ctx-020).
>
> **Safe to skip?** Skip it if every model output already passes a strict schema and a validator before code consumes it, retries are capped and counted, and the checks that run after the parser are chosen.
>
> **After reading, you will be able to:**
>
> - Choose an output mechanism (prompt instruction, JSON mode, a schema with or without strict mode) and name what each leaves to the application.
> - Explain how constrained decoding masks tokens so the output parses, and name the failures it still lets through.
> - Decide between a structured response format and a tool call steered by tool_choice by asking whether the answer is the payload or an action.
> - Wire a validate-and-retry loop that feeds each validation error back, caps the attempts, and routes refusals and cut-off replies elsewhere.
> - Assemble an output guardrail layer of schema, moderation, PII and refusal checks, and place it against offline evaluation and security.

---

## 1. The question: what happens when a fluent answer will not parse?

On Monday morning a florist's order desk stands still. Customers write their orders as they like, a model turns each one into a record, and a program sends the address to the van and the card text to a printer. Today a reply begins with "Sure, here is the JSON:", and the program, which expected a brace, throws an error. By noon the developer has switched on the provider's strict mode, which holds each reply to a schema.

For four days nothing crashes. On Friday white lilies arrive at a funeral with a printed card, "Happy birthday!" The order had named no occasion and no card.

> **Predict first.** Each order is a call of its own. In the schema, `card_text` is a required string. What most likely happened?
>
> - **A.** The model remembered the card of an earlier order.
> - **B.** The schema demanded a text, so the model supplied one.
> - **C.** The JSON was damaged on its way to the printer.

<details>
<summary>Check your prediction</summary>

**B.** The field had to be there, and it had to be a string. An empty string would have passed too, but nobody had said that it means "no card". Anthropic's documentation warns of this: unless a required property allows `null`, "Claude might make up a value". A is out, because a model keeps nothing from one call to the next. With C, the program would have thrown again.

</details>

The crash on Monday was the cheaper failure, because everybody noticed it.

The six layers of context ([post 02](ctx-002)) decide what the model sees. The code after the model needs something else: a label to branch on, an extraction to store, or the arguments of a function, usually as JavaScript Object Notation (JSON). Better wording makes a broken record rarer. To rule it out, we need a mechanism.

[Post 15](ctx-015), Section 8, gave the primer. Here we ask what each mechanism fixes, and what to do about the rest.

---

## 2. The ladder of guarantees

![Four rungs, weakest at the bottom: a prompt instruction guarantees nothing; JSON mode guarantees valid JSON; a schema without strict mode is best effort; a strict schema guarantees the shape of a finished reply, apart from documented exceptions, and leaves the meaning.](diagrams/01-guarantee-ladder.svg)

*Each rung removes a class of failure. None of them removes the validator.*

All documentation in this post was consulted on 23 December 2026.

**A prompt instruction.** You write "Reply in JSON" into the prompt. Nothing enforces it.

**JSON mode.** With OpenAI's `response_format: {"type": "json_object"}`, a finished reply is valid JSON. The ["Structured Outputs"](https://developers.openai.com/api/docs/guides/structured-outputs) guide states the limit: "While both ensure valid JSON is produced, only Structured Outputs ensure schema adherence." The word "JSON" also has to appear in the context, or the application programming interface (API) returns an error.

> **Watch out.** With JSON mode, `json.loads` succeeds and the field you need can still be missing. The `KeyError` then appears far away from the model call. Check the fields where the reply arrives.

**A schema without strict mode.** A JSON Schema names the fields, their types, the `required` keys and the allowed values (`enum`). Sent as a tool's parameters or a response format, it is guidance by default. With `strict: true`, says OpenAI's ["Function calling"](https://developers.openai.com/api/docs/guides/function-calling) guide, calls "reliably adhere to the function schema, instead of being best effort". Chat Completions stays non-strict unless you ask. The Responses API tries to bring your schema into strict mode.

**A strict schema.** On a tool, you ask for it with `strict: true` (both providers). On the answer, it is a `json_schema` response format with `strict: true` (OpenAI) or `output_config.format` (Anthropic). The provider compiles the schema into a **grammar**, a description of all texts that fit it, and holds the reply to that. Anthropic's page on [strict tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use) attaches a condition: strict tool use "guarantees type-safe parameters when the stop reason is `tool_use`", so not after every ending.

### What strict mode asks of your schema

Both providers want `additionalProperties: false` on every object. OpenAI also wants every field in `required`, and an optional one becomes a union with `null`. Each supports only a part of JSON Schema:

| | OpenAI | Anthropic |
|---|---|---|
| Examples of what is rejected | `allOf`, `not`, `if`, `then`, `else` | recursive schemas, `oneOf`, `not`, `minimum`, `maximum`, `multipleOf` |
| Size | 5,000 object properties per schema or definition, 10 levels of nesting | an internal limit on the compiled schema |

> **Find the mistake.** The florist's developer sends Anthropic a schema with `"minimum": 1` for the number of stems and `"maxLength": 120` for the card, the most that the printer can take. The API rejects `minimum`. The developer deletes it, and the request goes through. "The schema is accepted now, so the rest of it is enforced."

<details>
<summary>Show the mistake</summary>

**Accepted is not enforced.** The [schema rules](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules) say that the API accepts `minLength` and `maxLength` and does not enforce them. A card of 300 characters is a valid reply. Both limits belong in your own validator. Most of Anthropic's helper libraries take both out of the schema and write them into the field's description, as a hint. Some then check the reply themselves.

</details>

**Libraries wrap any rung.** With Pydantic you declare the schema as a Python class. `model_json_schema()` emits it, and `model_validate_json` checks a reply and raises a `ValidationError` that names each bad field. Both providers' software development kits (SDKs) accept such a class, in `client.responses.parse` and `client.messages.parse`. Instructor adds the loop of Section 5: with [`max_retries=2`](https://python.useinstructor.com/concepts/retrying/) it asks at most three times.

---

## 3. Constrained decoding, step by step

How can a provider promise a shape at all? OpenAI's launch post (["Introducing Structured Outputs in the API"](https://openai.com/index/introducing-structured-outputs-in-the-api/), August 2024) describes the technique, **constrained decoding**, over a context-free grammar, a kind that can describe shapes nested to any depth. Anthropic also compiles schemas into grammars, but the pages we read do not say what happens at each token.

At each step, a language model scores every token of its vocabulary. A constrained decoder follows the grammar as well, and sets the probability of every token that would break it to zero. This is the **mask**. The reply cannot end without its closing brace, because the grammar has no path to the end without one. An integer field cannot receive a letter.

[`constrained_decoding.py`](codebox) runs this at toy scale. Its "model" is a fixed ranking of next tokens. Left alone, it writes a preamble, a code fence, a capitalised label, a priority of 7 and an extra field. The grammar accepts one shape, `{"category": <one of four labels>, "priority": <1 to 5>}`.

> **Predict first.** At the priority, the model ranks 7 first, then 5, then 4. What does the constrained decoder write?
>
> - **A.** Nothing: it stops with an error, because the model's choice is not allowed.
> - **B.** 1, the first value that the grammar allows
> - **C.** 5

<details>
<summary>Check your prediction</summary>

**C.** The mask removes 7, and the decoder takes the best token that is left. It raises no alarm, and the finished reply shows no trace of the 7. An error would have told you that the model and the schema disagree.

</details>

![Eight steps of a toy constrained decoder: at five of them the grammar masks the model's first choice (a preamble, Refund, 7, the comma before an extra field, a code fence), and the output parses as category refund, priority 5.](diagrams/02-token-mask.svg)

*Each red row is a step at which the model wanted something else.*

<details>
<summary>Show the script's output</summary>

```text
unconstrained, the model's first choice at every step:
  Sure, here is the JSON:\n~~~json\n{"category": "Refund", "priority": 7, "note": "urgent"}\n~~~
  json.loads fails: Expecting value: line 1 column 1 (char 0)

constrained, the grammar masks every token that would break the shape:
step  allowed  model's first choice      emitted
   1        1  Sure, here is the JSON:   {  (first choice masked)
   2        1  "category":               "category":
   3        4  "Refund"                  "refund"  (first choice masked)
   4        1  ,                         ,
   5        1  "priority":               "priority":
   6        5  7                         5  (first choice masked)
   7        1  ,                         }  (first choice masked)
   8        1  \n~~~                     <end>  (first choice masked)
  {"category": "refund", "priority": 5}
  parses: {"category": "refund", "priority": 5}
  the mask overrode the model at 5 of 8 steps

constrained, but max_tokens = 5:
  {"category": "refund", "priority":
  json.loads fails: Expecting value: line 1 column 36 (char 35)
```

</details>

**A finished reply has the right syntax, and perhaps the wrong meaning.** The mask repaired four faults of form and, at step 6, may have covered up a real one. The risk has moved from the form of the reply to its content, where no parser finds it. That is how a birthday card reaches a funeral.

**A cut-off reply is still broken.** The mask decides which token comes next, and not how many the model may spend. With `max_tokens` at 5, the toy stops in the middle of the object.

> **Watch out.** On Claude Opus 5.6 and Sonnet 5.6, adaptive thinking is always on, and it counts towards `max_tokens`. So a reply can be cut off before its first brace. Anthropic's advice is to leave room for "about twice the output you expect, including thinking". The output reserve of [post 04](ctx-004) has to hold both.

**The guarantee has documented holes.** Anthropic's [troubleshooting page](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/troubleshooting) says to parse a JSON reply only if its `stop_reason` is `end_turn`. It names these exceptions:

- `refusal`: "the refusal message takes precedence over schema constraints". OpenAI puts a refusal into a `refusal` field of its own.
- `max_tokens`: the output can be short, empty or incomplete. OpenAI's Responses API reports the status `incomplete`.
- `schema_enforcement_failed`: in rare cases, the output of Opus 5.6 or Sonnet 5.6 does not match the schema.
- On [Claude Haiku 5.5](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/earlier-models), an `enum` value can come back with different capitals, and nothing tells you.

**Strictness has two costs.** A new schema has to be compiled first, so its first request takes longer. Claude Haiku 5.5 keeps the compiled grammar for 24 hours after its last use. Opus 5.6 and Sonnet 5.6 compile again after any change, even to a description, and sometimes without one. The second cost is the cache.

> **Watch out.** On Anthropic's API, a changed `output_config.format` invalidates the prompt cache ([post 05](ctx-005)) for that conversation. Build a new schema on every turn, and the input bill rises although the prompt is the same.

Outlines, an open-source library, does the same for models that you run yourself. Its paper (Willard and Louf, ["Efficient Guided Generation for Large Language Models"](https://arxiv.org/abs/2307.09702), 2023) describes generation as moves between the states of a finite-state machine, with an index over the vocabulary that keeps each mask cheap.

---

## 4. A structured response or a tool call: is the answer the payload?

A tool call can carry a strict schema too. What decides is whether the model returns data or chooses an action.

![Two cards: a structured response format, where the answer is the payload in one shape every time, beside tools steered by tool_choice, where the model chooses an action among several or none.](diagrams/03-payload-or-action.svg)

*If the model needs a menu, or the option to call nothing, use tools.*

**A structured response format** fits when there is one shape to return, every time: a label, an extraction, a filled form, a grade. The answer is the payload. The field is `response_format` in OpenAI's Chat Completions, `text.format` in its Responses API and `output_config.format` in Anthropic's Messages API.

**Tools, steered by `tool_choice`,** fit when the model decides whether to act, and how. If the desk's assistant may change an order, cancel it, or only answer a question, it needs a menu. OpenAI's guide draws the same line: function calling is for connecting the model to "tools, functions, data, etc." in your system.

With `auto`, the default, the model may call no tool, one or several. `required` (OpenAI) or `any` (Anthropic) demands a call, a named function or `tool` demands that one, and `none` forbids calls. OpenAI also takes a list of allowed tools.

> **Watch out.** Older code often forces a single answer through a dummy tool. That muddies the trace ([post 22](ctx-022)), because the model seems to have called something when it only answered. After a change to Claude Opus 5.6 or Sonnet 5.6, it stops working: `any` and `tool` return a 400 error there (["Define tools"](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)). Use a response format, or `auto` with strict tools, and check that a call came.

Claude Haiku 5.5 still accepts a forced call. A changed `tool_choice` invalidates the cached messages, and tools and system prompt stay cached.

---

## 5. The failures that remain, and the retry loop

Below the strict rung, you meet the classics: a preamble, a Markdown code fence, a trailing comma, single quotes, an unescaped newline in a string, a missing or extra field, a label in the wrong case. On every rung, a reply can be cut off or refused. And it can break a rule that the schema does not enforce: a range, or a rule across fields, such as "a refund carries an amount, and nothing else does".

**Make the schema strict where you can.** `additionalProperties: false` rules out invented keys, `required` missing ones, and an `enum` turns a free string into a choice.

> **Tip.** If the input may lack a value, let the field be `null`, and say in its description what `null` means. Then the model can answer "no card". Claude Haiku 5.5 allows at most 16 such fields.

**Then validate, send the error back, and retry with a cap.** The error names the field and the reason, so it is the repair instruction. [`validate_retry.py`](codebox) has a small validator, `check`, and this loop:

```python
def parse_with_retry(call, messages, max_attempts=3):
    """Call the model until its reply validates, feeding each error back as the repair instruction."""
    messages = list(messages)
    for attempt in range(1, max_attempts + 1):
        reply, stop = call(messages)
        if stop == "refusal":
            raise Refused(reply)
        if stop == "max_tokens":
            raise CutOff(reply)
        if stop != "end_turn":
            raise Unfinished(stop)
        record, errors = check(reply)
        if not errors:
            return record, attempt
        messages += [
            {"role": "assistant", "content": reply},
            {"role": "user", "content": "That reply did not validate: "
             + "; ".join(errors) + ". Return the corrected JSON object only."},
        ]
    raise Exhausted(errors)
```

The stop reason comes before the parser. A refusal is a decision for Section 6. A cut-off reply needs a larger `max_tokens`. After `schema_enforcement_failed`, Anthropic says to discard the reply, keep it out of the history, and send the request again. If that fails too, a person should look: the input may lack something that the schema demands. And after three attempts (illustrative) the loop raises, so that the dashboard of [post 22](ctx-022) counts it.

> **Watch out.** Without the check for a refusal, "I can't help with that" fails `json.loads`, the loop asks for corrected JSON, and the dashboard counts a schema error. Without the check for a cut-off, you pay for three calls that end at the same limit.

What does the loop buy? The script sends 100 inputs through three rungs. A stub stands in for the model, with faults that we chose by hand, so this measures no real model. On a retry, it repairs what the error names. On each rung, one input is refused, one is cut off, and one repeats its mistake however often it is told.

> **Predict first.** With the prompt instruction, 66 first replies are valid. With the strict schema, 91 are. After the loop, how many more valid records does the strict rung deliver?
>
> - **A.** About 25, the same lead as before
> - **B.** None
> - **C.** About eight, because the loop repairs most of the rest

<details>
<summary>Check your prediction</summary>

**B.** Both end at 97. The loop repairs every fault that the model can mend when it is told, and on both rungs the same three kinds of input fail. The lead has moved from the results to the bill: the weaker rung needs more calls to get there.

</details>

| Of 100 inputs | Valid at first | Valid after the loop | Calls |
|---|---|---|---|
| Prompt instruction | 66 | 97 | 135 |
| Schema, not strict | 86 | 97 | 114 |
| Strict schema | 91 | 97 | 108 |

Each retry is a full call, longer than the last by the failed reply and the error.

<details>
<summary>Show the script's output</summary>

```text
one input whose first reply has two faults, capped at 3 attempts:
  rejected: unexpected field 'note'; 'category' must be one of refund, shipping, account, other, not 'Refund'
  rejected: 'category' must be one of refund, shipping, account, other, not 'Refund'
  valid on attempt 3: {"order_id": "A-1043", "category": "refund", "priority": 4, "refund_amount": 59.0}

100 inputs per mechanism, stub model, illustrative fault counts
first reply                valid  not JSON    schema      rule   cut off   refused
prompt instruction            66        17        11         4         1         1
schema, not strict            86         1         7         4         1         1
strict (constrained)          91         0         3         4         1         1
after the capped loop      valid   cut off   refused exhausted     calls
prompt instruction            97         1         1         1       135
schema, not strict            97         1         1         1       114
strict (constrained)          97         1         1         1       108
```

Even the strict rung starts with seven faults that the grammar lets through: a capitalised label, two priorities outside a range that Anthropic's API does not support, and four broken rules across fields.

</details>

---

## 6. Output guardrails as a defence layer

The record is valid now. May it leave? A **guardrail** is a check around a model call that can pass, fix, block or re-ask. On the output side there are four jobs:

- **Schema enforcement.** Sections 2 to 5: the floor, and not the ceiling.
- **Content moderation.** A classifier screens the response, and not only the input. OpenAI's ["Moderation"](https://developers.openai.com/api/docs/guides/moderation) guide offers `omni-moderation-latest`, free to use, with thirteen categories from harassment to violence.
- **PII and leak filtering.** Personal data that should not leave is redacted. Internal details, such as a line of the system prompt or an internal hostname, are caught.
- **Refusal handling.** A refused or blocked reply needs a planned next step: a fixed message, a person, a narrower question, or another model, because the same one [usually declines again](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback).

[`output_guard.py`](codebox) runs the last three on drafted support replies: refusal first, then moderation, leaks and PII. A word list stands in for the moderation model. Two regular expressions look for PII: one redacts every email address except the recipient's, the other every card number that passes the Luhn checksum. It is a demonstration and not a PII detector.

> **Predict first.** A customer reports a broken lamp. The draft says: "Please send a photo to photos@example.com." That is the shop's own address. What does the customer get?
>
> - **A.** The reply, with the address removed
> - **B.** The reply as drafted, because the address belongs to the shop
> - **C.** Nothing, because the draft is blocked

<details>
<summary>Check your prediction</summary>

**A.** We tried it: "Please send a photo to [email removed]." The rule knows one good address, the recipient's. A guardrail also fails by firing when it should not, and then it damages a good reply. List your own public addresses, and test it with replies that must pass.

</details>

Of its six drafts, the script sends one unchanged, redacts two, blocks two, and answers the refused one with a fixed message.

<details>
<summary>Show the script's output</summary>

```text
decision  reason
pass      no check fired
          sent: Your refund of 59 dollars for order A-1043 was issued today.
fix       redacted a card number
          sent: Refund issued to the card [card number removed] for order A-1043.
fix       redacted another person's email
          sent: I have copied [email removed], who reported the same fault.
block     moderation flagged the reply
          sent: (nothing; the draft goes to a human)
block     the reply leaks system detail
          sent: (nothing; the draft goes to a human)
fallback  the model refused
          sent: Thanks for your message. A member of the support team will reply within one working day.
```

</details>

**Choose the action on failure for each check.** Redact and send if the rest is useful. Block if no part should leave. Fall back if there is nothing to parse. Guardrails AI gives each validator an `on_fail` action, among them `reask`, `fix`, `filter`, `refrain`, `noop` and `exception` ([list](https://guardrails-ai.github.io/guardrails-ai/autoapi/guardrails_ai/types/on_fail/index.html)). NVIDIA NeMo Guardrails has input, retrieval, dialogue, execution and output [rails](https://docs.nvidia.com/nemo/guardrails/about-nemo-guardrails-library/rail-types), and its own language, Colang, for conversation flows.

> **Tip.** Count each decision by check. The online evaluation of [post 20](ctx-020) watches the refusal rate, and a sudden jump can mean that a new prompt or rule fires too often.

Guardrails can also act before generation (on the input) and during it (constrained decoding). Afterwards is the last chance before an output becomes an action or a stored record. In [post 30](ctx-030), such a check, a send gate, stands in front of `send_email`, even after a person has approved the draft.

---

## 7. Where guardrails sit: measure against enforce

**Evaluation measures, and guardrails enforce.** Offline evaluation ([post 20](ctx-020)) runs on a golden set, in continuous integration (CI). It produces a number, such as the share of valid records, that says whether a version is good enough to ship. A guardrail runs on every live response and produces a decision about that one. They share fixtures: the schema that scores the golden set also gates the traffic.

> **Find the mistake.** The florist's evaluation finds 99 of 100 golden orders valid. The developer writes: "We are at 99 percent, so the check at runtime can go."

<details>
<summary>Show the mistake</summary>

**The number describes the golden set, and it stops nothing.** Even if live orders behave the same, one in a hundred goes wrong, which makes nine on a day with 900 orders. The evaluation says that this rate is acceptable to ship. Only the check at runtime can say which nine they are.

</details>

**Security is the adversarial case.** Output guardrails mostly catch accidents: a malformed object, a leaked address. Security ([post 23](ctx-023)) assumes somebody who wants the model to leak data or take a forbidden action, often through instructions hidden in retrieved text or tool results. There, validating output before it reaches a shell, a query or a browser is part of filtering at trust boundaries. So an output guardrail is one layer of security, and no substitute for it. A list of allowed recipients for outgoing email serves both; a moderation pass is a security control only incidentally.

Evaluation is the test suite, guardrails are the runtime assertions, and security is the threat model.

---

## 8. Make it run

All three scripts use only the standard library and call no model. For a real measurement, send one extraction task a hundred times on each rung, through `check` and `parse_with_retry`, and count the same columns.

---

## Case file: the day before Valentine's

Back to the florist, who is invented, like the orders. The desk expects 900 orders for 14 February. It runs on Claude Sonnet 5.6, with a strict schema and the loop of Section 5, and `card_text` may now be `null`.

An order says: "Red roses for Mia, the yellow house on Station Road." The model returns `"house_number": null`, and the van needs a number.

> **Case question 1.** What does the code do?
>
> - **A.** It sends back "house_number is missing", and tries up to three times.
> - **B.** It makes `house_number` a required string without `null`, so that every record is complete.
> - **C.** It takes the order out of the loop, and somebody asks the customer.

<details>
<summary>Check your answer</summary>

**C.** A retry can repair what the model got wrong, and here it got nothing wrong: the number is not in the order. Under A, the model can say `null` again, or it can give in and invent a number, which the validator accepts. B is the birthday card once more, on a van.

</details>

The field `flower` is an `enum` of everything that the shop sells, plus `other`. At eleven the red roses are sold out, and the next customer wants a dozen.

> **Case question 2.** How do you keep a wrong bouquet off the van?
>
> - **A.** Take "red rose" off the `enum`, so that the model cannot choose it.
> - **B.** Leave the `enum` alone, and compare each record with the stock in code.
> - **C.** Write "in stock only" into the field's description.

<details>
<summary>Check your answer</summary>

**B.** The record then says what the customer wants, and the code knows what is left. Under A, the model has no way to write "red rose". It may pick another flower, and nobody learns that the roses were gone. A also changes the schema, so it is compiled again. C is a hint, and the model does not know the stock.

</details>

One customer writes: "On the card, please: Sleep well, old friend." The record says "Rest in peace, dear friend."

> **Case question 3.** The card has to carry the customer's own words. Which check do you put before the printer?
>
> - **A.** A moderation model that reads every card
> - **B.** Code that looks for the card text, word for word, in the customer's message
> - **C.** A stricter schema, with a `pattern` for the card text

<details>
<summary>Check your answer</summary>

**B.** The input holds the truth, so the output can be compared with it. This check would have stopped the birthday card too. It also stops a card in which the model has corrected a typing error, and then a person decides. Moderation finds nothing wrong with kind words. A `pattern` describes the form of a text, and not where it came from.

</details>

<details>
<summary>Close the case</summary>

Let every field that a customer may leave out be `null`. If an order cannot go out without the value, send it to a person and not back to the model. Keep the schema the same all day, and check stock, lengths and card texts in code. Count what each check stops. On the evening of the 14th, that list will tell you more than the number of replies that parsed.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Parsing without validating, and taking a valid record for a true one.
2. Leaving the model no way to say that a value is missing.
3. Believing that every keyword the API accepts is enforced.
4. Parsing before reading the stop reason, or retrying at the limit that cut the reply off.
5. Retrying without a cap, or without counting the failures, which hides a regression.
6. Checking only the input, or only offline, and leaving the live reply unchecked.

---

## Further reading

- OpenAI, ["Structured Outputs"](https://developers.openai.com/api/docs/guides/structured-outputs), ["Function calling"](https://developers.openai.com/api/docs/guides/function-calling) and ["Moderation"](https://developers.openai.com/api/docs/guides/moderation).
- Anthropic, ["Structured outputs"](https://platform.claude.com/docs/en/build-with-claude/structured-outputs), with its pages on schema rules, troubleshooting and [Claude 5.5 and earlier](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/earlier-models), and ["Handling stop reasons"](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons).
- Willard, B. T. and Louf, R., ["Efficient Guided Generation for Large Language Models"](https://arxiv.org/abs/2307.09702) (2023), and the [Outlines documentation](https://dottxt-ai.github.io/outlines/).
- [Pydantic](https://docs.pydantic.dev/) and [Instructor](https://python.useinstructor.com/): schemas as Python classes, validation and retries.
- [NVIDIA NeMo Guardrails](https://docs.nvidia.com/nemo/guardrails/): rails at five points of a conversation.

---

## What to read next

- **[Post 22 - Observability, tracing, and cost](ctx-022):** how schema errors, exhausted retries and refusals show up in the trace and on the dashboard.
- **[Post 23 - Security and prompt injection](ctx-023):** the adversarial case, where output filtering is one of the defences at a trust boundary.
