# 15 - Tools and MCP

> **TL;DR.** A model never sees the code behind a tool. It sees text: a name, a description and a list of parameters. We write that text well, price a catalogue of fifty tools, and cut it to five, which saves less than you might expect. We also look at what the Model Context Protocol (MCP) takes off your hands, and at limits that neither a prompt nor a schema can enforce.

![A host holds the model's six-layer window and one MCP client per server. The refunds-demo server exposes a tool, a resource and a prompt over stdio; the tool's schema lands in 02 Tools and MCP descriptions, an attached resource in 04 Retrieved chunks, a picked prompt in 06 User instruction.](diagrams/00-hero-mcp-roles.svg)

*MCP connects an application, the host, to servers. What they offer reaches the model as text, in one of its six layers ([post 02](ctx-002)).*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **You pay for every tool in the window, used or not.** Our fifty toy tools take an estimated 6,348 tokens on each call.
- **The description decides whether a tool is used well.** Write six parts: name, summary, when to use it, when not to, typed parameters, and an example.
- **Fewer tokens can cost more.** On Claude Sonnet 5.6, five tools chosen afresh for each call cost more than twice as much as all fifty read from the cache. What selection buys is attention and space.
- **MCP changes how tools are connected, not what they cost in the window.** A server with 200 tools fills it like any other 200.
- **Limits belong in code.** A prompt asks. The tool or the host can refuse.
- **A strict schema checks the form of a call.** It cannot tell the right order from the wrong one.

**Have ten minutes?** Read [Section 4](#4-the-catalogue-problem-and-runtime-selection) for the price of a catalogue, [Section 6](#6-permissions-and-confirmations) for a refund limit with a hole in it, and [the case file](#case-file-two-tugs-at-six).

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 09 - Select strategies](ctx-009), [Post 14 - The system prompt as software](ctx-014).
>
> **Safe to skip?** You can skip this post if you can write a six-part tool description, cut a priced catalogue by selection without breaking the cache, and place MCP's three roles in the six layers.
>
> **After reading, you will be able to:**
>
> - Design a tool description with a name, a summary, when to use it, when not to, typed parameters and an example, so the model calls it correctly.
> - Price a tool catalogue in tokens per call, cut it with a runtime selection step, and say what selection does to the prompt cache.
> - Name what MCP's host, client and server each own, and decide when MCP is the right integration and when bespoke glue still wins.
> - Choose between a tool call and a structured response format for a task, and say what a strict schema does and does not guarantee.
> - Enforce a tool's permissions and output size in code, with confirmations, capability scoping, an audit log and a sandbox, rather than in the prompt.

---

## 1. The question: why are tools a context-engineering topic?

At 04:50 a ship waits outside a harbour. The officer at the pilot station asks the new assistant: "Will there be enough water for the *Marlena* at six?" It answers at once, with the water level of 04:50. It had called `get_tide`, which reads the gauge, and not `tide_table`, which looks ahead. Both tools work. Both have the same description: "Returns the tide."

The developers found no fault in the code, and the model had never seen it. For the model, a tool is text: a name, a description, and a schema of its parameters in JavaScript Object Notation (JSON). From that text it decides whether to call the tool. Then it writes the call, and your application runs it.

> **Predict first.** The officer types "Thanks, that is all." The assistant says goodbye and calls nothing. The application offers it 50 tools. How many of their definitions are billed on this call?
>
> - **A.** None, because no tool was used
> - **B.** Only those of the tools called earlier in the conversation
> - **C.** All fifty

<details>
<summary>Check your prediction</summary>

**C.** The model has no memory between calls, so the application sends the definitions each time. Only then can the model decide that it needs none of them. A cache lowers the price of these tokens, but they are still billed.

</details>

The definitions form layer 02, tools and MCP descriptions. OpenAI's ["Function calling"](https://developers.openai.com/api/docs/guides/function-calling) guide says that they "count against the model's context limit and are billed as input tokens". Anthropic's application programming interface (API) adds a system prompt of its own, 285 tokens for Claude Sonnet 5.6 (["Tool use with Claude"](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview)). All documentation in this post was consulted on 23 December 2026.

So every tool in view costs space and money, and every tool out of view is an ability the model lacks.

---

## 2. The iron triangle

Three properties of a tool catalogue pull against each other:

- **Catalogue size**: how many tools the system has.
- **Description quality**: how specific and complete each description is.
- **Runtime selection**: how strictly the application filters the tools before the model sees them.

Layer 02 holds roughly the tools shown times the tokens per tool, so without selection, size and quality cannot both grow inside a fixed budget. Of a large catalogue, rich descriptions and no extra machinery, you get two:

![A triangle of three goods: no selection step, a large catalogue, rich descriptions. No selection with a large catalogue cuts descriptions and invites confusion; no selection with rich descriptions keeps the catalogue small; a large catalogue with rich descriptions pays for runtime selection. All three at once, in red, overflows layer 02 and risks a tool-storm.](diagrams/01-iron-triangle.svg)

*Each side is a pair that you can have, and its price.*

- *Large catalogue, no selection, descriptions cut to fit*: the model chooses from one-line summaries and mixes tools up, the confusion of [post 06](ctx-006).
- *Rich descriptions, no selection, a small catalogue*: the comfort zone, until the product needs more abilities.
- *Large catalogue and rich descriptions*: you pay for selection, with a pipeline, a retrieval step and a decision about the cache (Section 4). Without it, layer 02 outgrows its budget, and a tool-storm, call after call without progress, can follow.

> **Watch out.** Nobody decides to have 180 tools. A catalogue grows one MCP server at a time, each connected for one feature and bringing all its tools.

---

## 3. Designing a single tool

Anthropic's ["Define tools"](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools) page calls detailed descriptions "by far the most important factor in tool performance" and asks for at least three to four sentences per tool. We write six parts:

![The JSON definition of search_shipments with six numbered markers: the name; the summary; when to use it; when not to, naming get_shipment; the parameters, with a status enum and additionalProperties false; and an input example.](diagrams/02-tool-anatomy.svg)

*Parts 2 to 4 are sentences of the description, part 5 is the schema, and part 6 is an example.*

1. **Name.** A verb and an object, such as `search_shipments`, with one convention for the whole catalogue. `get_user`, `fetch_user` and `list_users` side by side invite confusion. Across several services, put the service in front (`github_list_prs`).
2. **One-line summary.** What the tool does, in about 10 to 15 words.
3. **When to use it.** One sentence that names the situation: *"Use it when the user describes shipments but gives no shipment id."*
4. **When not to use it.** One sentence that names the neighbour: *"Do not use it when a shipment id is known; use get_shipment instead."* The two tide tools had none.
5. **Parameters.** Each has a type and a one-line description, and is marked if required. Where the values are known, list them in an enum: a free `status` string can come back as "failed", "Failed" or "delivery failed". Setting `additionalProperties` to false rules out invented arguments, once something enforces it (Section 8).
6. **One worked example.** Anthropic's API has a field for it, `input_examples`. A simple one costs about 100 tokens, says the page, and you should check it against the schema yourself.

> **Tip.** If a description of 300 tokens is mostly disclaimers, move them into code, where the tool can refuse a bad input. The text should make the tool easy to call right, not hard to call wrong.

> **Find the mistake.** The station's `book_tug` has all six parts, and its example passes the schema. Still, some tugs turn up on the wrong day. A part of it:
>
> ```json
> "properties": {
>   "ship_id": {"type": "string", "description": "Id in the ship register."},
>   "start": {"type": "string", "description": "Start of the job."},
>   "tugs": {"type": "integer", "description": "Number of tugs."}},
> ...
> "input_examples": [
>   {"ship_id": "S-114", "start": "tomorrow 06:00", "tugs": 1}]
> ```

<details>
<summary>Show the mistake</summary>

**The example teaches the model to write "tomorrow".** The schema accepts any string, so nothing complains. But "tomorrow" depends on who reads it and when, and a request made at 23:55 may be handled after midnight. Ask for a full date and time with its zone, in the description, in the schema (`"format": "date-time"`) and in the example. An example is there to be copied, so a careless one does harm.

</details>

---

## 4. The catalogue problem and runtime selection

If you load every tool, two things go wrong:

- **The window fills.** Five MCP servers (GitHub, Slack, Sentry, Grafana and Splunk) can bring about 55,000 tokens of definitions before any work starts, says Anthropic's ["Tool search tool"](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool) page.
- **The choice gets worse.** By the same page, Claude picks the right tool less reliably beyond 30 to 50 tools. OpenAI's guide suggests fewer than 20 functions at the start of a turn. In Breunig's report ([post 06](ctx-006)), a small model failed with 46 tools and succeeded with 19.

> **Tip.** First look for tools to merge. The "Define tools" page prefers one tool with an `action` parameter to three called `create_pr`, `review_pr` and `merge_pr`.

### Choosing tools for the turn

The way out is the pipeline of [post 09](ctx-009), over tool schemas. Index each schema offline. Then, for each turn, rewrite the query, retrieve candidates, re-rank them, and pack the best. Agent Skills do the same for instructions: only names and descriptions are loaded up front ([post 08](ctx-008)).

> **Watch out.** Index the whole schema, parameters included. If the index sees only a name and a thin summary, every `search_` tool looks like the others, and first the search and then the model has to guess.

[`catalogue_budget.py`](codebox) tries the smallest version on a toy shop with ten services and five operations each. It scores a schema by the words that it shares with the turn, rare words counting more.

<details>
<summary>Show the rule as code</summary>

```python
def select_tools(turn, catalogue, k=5):
    """Score each schema by the words it shares with the turn, rarer words weighing more; keep the top k."""
    docs = [words(json.dumps(tool)) for tool in catalogue]
    df = Counter(w for d in docs for w in d)
    query = words(turn)
    scores = [sum(math.log(len(docs) / df[w]) for w in query & d) for d in docs]
    ranked = sorted(range(len(catalogue)), key=lambda i: -scores[i])  # ties keep catalogue order
    return [catalogue[i] for i in ranked[:k]]
```

</details>

The turn is "Order A-4821 shipped last week, but the tracking number shows no delivery. Where is it?" The step keeps `get_shipment`, `search_orders`, `get_order`, `search_shipments` and `create_order`. Two are near misses that a reranker should demote: `create_order`, and `search_orders`, although the order id is known.

| In layer 02 | Estimated tokens | Dollars per call, uncached |
|---|---|---|
| 50 rich tools | 6,348 | 0.012696 |
| 50 thin tools, summaries only | 2,430 | 0.004860 |
| 5 rich tools, selected | 681 | 0.001362 |

Prices are for Claude Sonnet 5.6, at 2 dollars per million input tokens ([post 05](ctx-005)). The estimate assumes four characters per token. OpenAI's `o200k_base` encoding counts 9 to 15 percent fewer, and neither is Claude's tokeniser ([post 04](ctx-004)).

<details>
<summary>Show the script's output</summary>

```text
catalogue: 50 tools; one turn: 'Order A-4821 shipped last week, but the tracking number shows no delivery. Where is it?'
selected: get_shipment, search_orders, get_order, search_shipments, create_order
trim(keep=5) instead: search_orders, get_order, create_order, update_order, cancel_order (644 estimated tokens)

tools in layer 02            estimate  o200k_base  dollars per call at 2 per million
50 rich, no selection            6348        5680  0.012696
50 thin, no selection            2430        2075  0.004860
5 rich, selected                  681         621  0.001362
selection keeps 681 of 6348 estimated tokens (10.7 percent)
50 rich read from cache at 0.10 per million: 0.000635 dollars per call

validate {"email": "ana@example.com", "status": "delivery_failed"}: valid
validate {"email": "ana@example.com", "status": "failed"}: ["$.status: 'failed' not in enum ['in_transit', 'delivered', 'delivery_failed']"]
validate {"shipment": "A-4821"}: ["$: additional property 'shipment' is not allowed"]
```

The companion package's `trim` keeps the first five tools of the catalogue, and no shipment tool is among them. The last three lines show its validator (Section 8), which rejects a value that is not in the enum, and an invented argument.

</details>

### Selection and the cache

Selection keeps 10.7 percent of the tokens, and there is a catch. Tool definitions stand at the front of the prefix that a prompt cache reuses. The same fifty on every call can be read from the cache, on Claude Sonnet 5.6 at 0.05 times the input price. Five tools chosen afresh for each call are new text, at the full price:

![Two bar charts for the toy catalogue on Claude Sonnet 5.6. Left, estimated tokens per call: 50 rich tools 6,348, 50 thin tools 2,430, 5 selected tools 681. Right, dollars per 1,000 calls: 50 rich uncached 12.70, 5 selected uncached 1.36, 50 rich read from the cache 0.63.](diagrams/03-selection-budget.svg)

*A tenth of the tokens, at more than twice the price of the cached catalogue, if the five change on every call.*

The cached catalogue costs 0.000635 dollars a call, the five selected tools 0.001362. And whatever follows changed tools, such as the system prompt, has to be computed again too. Here selection buys attention and window space, not money. (Keep the five for a whole turn, and from the third call on they are cheaper, counting the tools alone.)

> **Predict first.** Our toy tools average 127 tokens. How large must the cached catalogue be before five selected tools, 681 uncached tokens, are cheaper?
>
> - **A.** Larger than about 54 tools
> - **B.** Larger than about 107 tools
> - **C.** Larger than about 1,000 tools

<details>
<summary>Check your prediction</summary>

**B.** A cached token costs a twentieth of a new one, so 681 new tokens cost as much as $681 \times 20 = 13{,}620$ cached ones, and $13{,}620 / 127 \approx 107$ tools. Answer A is right for Claude Haiku 5.5, where a cache read costs a tenth of the input price. The count covers only the tool definitions. With the system prompt behind them, the limit lies higher still.

</details>

You can have both. Keep a fixed core of tools in the prefix, and add selected ones after it. Anthropic's tool search does this: tools marked `defer_loading` stay out of the prefix, and those that Claude finds are added to the conversation. ["The prefix is untouched, so prompt caching is preserved."](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-use-with-prompt-caching)

> **Good to know.** Anthropic's ["Code execution with MCP"](https://www.anthropic.com/engineering/code-execution-with-mcp) (November 2025) presents MCP servers to the agent as files of code. The agent reads a definition when it needs it, and filters results in code. In the article's example, 150,000 tokens become 2,000.

Put a few essential tools into that core, whatever their score. And log each selection with its scores, so that you can answer "why did the agent not use tool X?"

---

## 5. MCP: host, client and server

So far, every tool was ours. The **Model Context Protocol** is an open standard for connecting to tools that others have built. Anthropic introduced it in November 2024 ([why](mcp-001), in *What The Hell is MCP?*), and we follow the revision of 2026-07-28 ([modelcontextprotocol.io](https://modelcontextprotocol.io/)). The figure at the top shows three roles:

- **Host**: the application the user works in, such as Claude Desktop, Cursor or VS Code. It owns the model, the conversation and every consent decision.
- **Client**: a connector inside the host, for exactly one server.
- **Server**: a process, local or remote, that offers tools, resources and prompts, the three **primitives**.

Messages are JSON-RPC 2.0 (remote procedure calls in JSON). They travel over standard input and output (stdio) to a subprocess that the client starts, or over Streamable HTTP (Hypertext Transfer Protocol) to a remote server. Who decides to use a primitive settles where it enters the window:

| Primitive | Controlled by (specification) | Enters the window as |
|---|---|---|
| Tools | the model | layer 02, tools and MCP descriptions |
| Resources | the application | content the host attaches, for example in layer 04, retrieved chunks |
| Prompts | the user | a template the user picks, which becomes layer 06, the user instruction |

> **Predict first.** Between two calls, a server that you use grows from 12 tools to 30. Your own code is the same, and your host passes on every tool that a server lists. What has changed on the second?
>
> - **A.** The prompt is longer, and the cached prefix no longer matches.
> - **B.** Nothing, until you update your client.
> - **C.** Nothing, unless the model calls a new tool.

<details>
<summary>Check your prediction</summary>

**A.** The host asks the server for its tools and writes the answer into layer 02. Eighteen new definitions join every call, and the front of the prefix is different. So people whom you have never met can edit your prompt, and a changed description would do it too. Let the host pass on only the tools on a list that you keep, and review changes to that list.

</details>

### When bespoke glue still wins

MCP pays when the server is somebody else's, or when several hosts share it: one server reaches Claude Code, Cursor and your own agent, without three adapters. A tool that serves one application and is tied to its state is simpler as a plain definition: no subprocess, no protocol, one place to test.

Three jobs stay with the host:

- **Catalogue size.** A server's 200 tools fill layer 02 like any other 200, unless the host selects.
- **Security.** "MCP itself cannot enforce these security principles at the protocol level", says the specification. The host has to (Section 6). [Post 23](ctx-023) covers the attacks.
- **Observability.** The host records what the agent did with a tool, why, and at what cost ([post 22](ctx-022)).

**MCP is the bus, not the car.**

### A small server

The quickstart companion, [`server.py`](codebox), has 54 lines: one tool, one resource (`refunds://policy`) and one prompt (`draft_refund_reply`) around a module of refund rules. The tool, `check_refund`, takes an order id and an amount:

<details>
<summary>Show the tool's code</summary>

```python
@mcp.tool()
def check_refund(order_id: str, amount_usd: StrictFloat) -> dict:
    """Check whether a refund may proceed for an order. Returns a structured decision."""
    order = lookup_order(order_id)  # the order's facts come from the store, never from the model
    if order is None:
        return {"eligible": False, "requires_manager_approval": False, "reason": f"Unknown order {order_id}."}
    d = check_refund_eligibility(order, amount_usd)
    return {
        "eligible": d.eligible,
        "requires_manager_approval": d.requires_manager_approval,
        "reason": d.reason,
    }
```

</details>

A decorator turns the function's name, type hints and docstring into the tool's name, schema and description. By Section 3, this docstring is too thin: it does not say when to use the tool, or when not to.

> **Watch out.** Look at what the tool does *not* ask for. If the model supplied the order total, a wrong or injected number would pass the check. Take the id from the model, and look up the rest.

---

## 6. Permissions and confirmations

Some tools act on the world: they refund money, send email, deploy code. "Do not call `delete_account` without confirmation" in a system prompt is followed most of the time. **The prompt is not a permission system.** Three patterns put the boundary into code.

**Confirmation.** The agent proposes, the user confirms, the host executes. Make this the default for irreversible actions, at the cost of one round trip. The MCP specification is stricter: hosts "must obtain explicit user consent before invoking any tool".

**Capability scoping.** The tool refuses what lies outside its scope, however the request is worded. [`refund_gate.py`](codebox) tries the quickstart's rules on four requests:

```text
A-4821    120.00  eligible=True, manager=False   Eligible for automatic refund.
B-1177   1500.00  eligible=True, manager=True    Eligible, but $1500.00 is over $1000 and needs manager approval.
C-0932     80.00  eligible=False, manager=False  Outside the 30-day return window (41 days since purchase).
D-5510     95.00  eligible=False, manager=False  Requested $95.00 exceeds order total $60.00.
```

**Audit.** Log every tool call with its request, arguments, result, user and session ids.

> **Find the mistake.** Order B-1177 is three days old and came to 2,400 dollars. A tester sees its 1,500-dollar refund held for a manager and signs off: "Nobody gets more than 1,000 dollars back without a manager."

<details>
<summary>Show the mistake</summary>

**Ask for 750 dollars, twice.** Each request is recent, below the order total and below 1,000 dollars, so the gate calls both "Eligible for automatic refund". It judges one request at a time, and this demo does not record a refund. The rule has to add up what the store says was already paid back on the order. Code enforces the rule that you wrote, not the one that you meant.

</details>

---

## 7. Sandboxing: keep tool noise out of the window

What a tool returns enters the window on the next call. [Post 13](ctx-013), Section 6, shows the cure, a wrapper that keeps the noise outside (not the security sandbox of [post 23](ctx-023)). For the design of a tool, it means:

- **Return a structured result:** `{"ok": true, "duration_ms": 8742}`, and not pages of install output.
- **Keep the full log on disk,** with its path in the result, so that a person can open it.
- **Extract or truncate what is large.** From a web page, return the main text and archive the markup.

---

## 8. Structured output: when the answer is the payload

In a tool call, the model writes a JSON object so that code can act on it. In **structured output**, it writes one so that code can read the answer. By default, the schema of either is only guidance.

**The guarantee comes from strict mode.** With `strict` set to true, says OpenAI's guide, function calls "reliably adhere to the function schema, instead of being best effort". Its Responses API tries to bring your schema into strict mode, while Chat Completions stays non-strict by default. Anthropic has `strict: true` for tools and `output_config.format` for answers (["Structured outputs"](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)). OpenAI's technique is [**constrained decoding**](https://openai.com/index/introducing-structured-outputs-in-the-api/): at each step, only tokens that the schema's grammar allows can be chosen.

> **Predict first.** You turn on strict mode for `book_tug`, with its ship id, start time and integer number of tugs. Which of these mistakes does it prevent?
>
> - **A.** A call with `"tugs": "two"`
> - **B.** Two tugs for a ship that asked for none
> - **C.** Two tugs at 06:00 yesterday

<details>
<summary>Check your prediction</summary>

**A.** The schema wants an integer, and "two" is a string. The other two calls have perfect form and are wrong about the world. Only a check that knows the harbour's ships and today's date can catch them.

</details>

Even the form has exceptions. A refusal, or a reply cut off at `max_tokens`, may not match the schema. In rare cases, Claude Opus 5.6 and Sonnet 5.6 stop with `schema_enforcement_failed`. Claude Haiku 5.5 may change the capitals of an enum value.

> **Watch out.** "The schema says so" is no reason to skip validation. Check the stop reason, validate at the boundary, as the companion's `validate` does, and send errors back in a retry. Anthropic's strict mode accepts a limit on string length without enforcing it, and rejects a `minimum`.

**Tool or structured response?** If the answer always has one shape (a label, an extraction, a filled form), use the field for it: `response_format` in OpenAI's Chat Completions, `text.format` in its Responses API, `output_config.format` at Anthropic. If the model chooses whether to act, and how, use tools. OpenAI's ["Structured Outputs"](https://developers.openai.com/api/docs/guides/structured-outputs) guide draws the same line.

> **Good to know.** An old recipe forces the answer through a dummy tool. That muddies the trace, because the model seems to have called something when it only answered. On Claude Opus 5.6 and Sonnet 5.6, a forced call returns an error.

[Post 21](ctx-021) goes deeper.

---

## 9. Make it run

The offline tests of both companions need no key and no network: 23 in [`test_toolschemas.py`](codebox) and 19 in [`test_refunds.py`](codebox), all passing. The server itself needs the `mcp` software development kit (SDK), and so does its one test. With the SDK, a few lines of configuration point Claude Desktop or Cursor at it.

<details>
<summary>Show the configuration</summary>

```json
{
  "mcpServers": {
    "refunds-demo": { "command": "python", "args": ["/abs/path/to/server.py"] }
  }
}
```

</details>

---

## Case file: two tugs at six

Back to the pilot station, invented like its rules. The assistant now has 60 tools, and a search picks five of them per turn. You decide what is repaired before the autumn storms.

At 05:10 the officer asks for a tug for one ship, and the assistant books it. Then: "And the same for the *Marlena*, please." The assistant replies that it cannot book tugs.

> **Case question 1.** What do you look at first?
>
> - **A.** The log of the tools selected for that turn
> - **B.** The "when not to use it" line of `book_tug`
> - **C.** The schema errors of `book_tug`

<details>
<summary>Check your answer</summary>

**A.** The second message mentions neither tugs nor booking, so a search with those words may well miss `book_tug`. If the tool was not among the five, the model never saw it, and neither its description nor its schema played a part. The log settles it. If it was among the five, look at B next. Then rewrite the query from the conversation, and put `book_tug` into the fixed core.

</details>

A harbour rule says that a ship longer than 180 metres needs two tugs. The *Marlena* has 190. With the search repaired, the assistant books one.

> **Case question 2.** Where does the rule go?
>
> - **A.** Into `book_tug`, with a new parameter `length_m` that the code checks
> - **B.** Into `book_tug`, which looks up the length by ship id and refuses
> - **C.** Into the schema, as `"minimum": 2` for `tugs`, with strict mode

<details>
<summary>Check your answer</summary>

**B.** The register knows the length. With A, the check is in code, and it still believes whatever number the model writes. C would force two tugs on every small ship, and Anthropic's strict mode rejects `minimum` anyway.

</details>

A tug costs money, so the host will ask the officer to confirm each booking.

> **Case question 3.** What does the officer see before clicking "yes"?
>
> - **A.** The assistant's own question, "Shall I book two tugs for the *Marlena* at six?"
> - **B.** A plain "Allow `book_tug`?", because the code has already checked the rule
> - **C.** The arguments of the call, with the ship's name looked up by id

<details>
<summary>Check your answer</summary>

**C.** The host executes the call and not the sentence. If the call holds the id of another ship, the sentence can still say *Marlena*, and the rule in the code may be satisfied too. The officer is the one check that knows which ship was meant, so show what will be done.

</details>

<details>
<summary>Close the case</summary>

Keep `book_tug` and the tide tools in the fixed core, and log what the search adds. Put the two-tug rule into the tool, with the length from the register. Confirm each booking on its real arguments, and log the call with its result. None of these repairs needs a better model, and none of them relies on the model's good behaviour.

</details>

---

## Common pitfalls

The traps, once more:

1. Giving two tools descriptions that only their authors can tell apart.
2. Connecting whole servers for the sake of one tool each.
3. Choosing tools afresh on each call, and paying more for fewer tokens.
4. Showing the model a careless example.
5. Checking a limit against a number that the model supplied, or against one request at a time.
6. Taking a valid call for a correct one.

---

## Further reading

- Anthropic, ["Introducing the Model Context Protocol"](https://www.anthropic.com/news/model-context-protocol) (November 2024).
- Model Context Protocol, ["Specification"](https://modelcontextprotocol.io/specification/2026-07-28), revision 2026-07-28: roles, primitives, transports and security principles.
- Anthropic, ["Define tools"](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools) and ["Troubleshooting structured outputs"](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/troubleshooting).
- Anthropic Engineering, ["Equipping agents for the real world with Agent Skills"](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills) (16 October 2025).
- [Pydantic](https://docs.pydantic.dev/), [Instructor](https://python.useinstructor.com/) and [Outlines](https://dottxt-ai.github.io/outlines/) (project documentation).

---

## What to read next

- **[Post 16 - Memory systems](ctx-016):** what an agent remembers between sessions, and how it finds it again.
- **[Post 29 - Build #2: MCP server from scratch](ctx-029):** a server for production, with tools, a resource, a prompt and a permission boundary.
