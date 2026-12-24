# 29 - Build #2: MCP server from scratch

> **TL;DR.** A server built on the Model Context Protocol (MCP) can pass all its tests and still pay out money that it should have kept. Ours has 135 lines of Python and offers an assistant three tools, one document and one prompt. We read it with [post 15](ctx-015) and [post 23](ctx-023) beside us, and ask of every rule: who makes it hold? We have run it with tests and a small client, and not yet with a live model.

![A host with an MCP client talks over stdio to the tool-library server. Its three tools reach layer 02, its resource file://deposit_policy.md layer 04 when the host attaches it, its prompt triage_intake layer 06 when the user picks it. A gate in repay_deposit checks the 100-dollar limit in code; AGENTS.md sits beside the server, outside the protocol.](diagrams/00-hero-build-mcp-server.svg)

*Three tools, a document and a prompt reach the model's window, each by a different hand. The limit on payments is a line of code.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **A rule holds where code checks it.** Our limit holds for every single payment. The rule that a tool must be back first stands only in the policy, so a deposit is paid for a drill that is still out.
- **The signature is the interface.** Type hints and limits become the schema that the model sees, and the SDK checks each call against it.
- **A direct Python call skips that check.** One of our tests failed for this reason, until each function checked its own inputs.
- **An ordinary exception tells the model nothing.** The message of a `ValueError` stays on the server. A `ToolError` gets through.
- **`AGENTS.md` does not travel.** The protocol carries descriptions and `instructions`, and a file beside the server is not one of them.
- **HTTP is a security decision.** Over stdio, one host talks to its own subprocess. Over HTTP, whoever reaches the port can call the tools, unless you add authentication.
- **A server without memory cannot add up.** Two payments of 75 dollars pass a limit of 100.

**Have ten minutes?** Read [Section 5](#5-the-permission-boundary) for the limit and what it misses, [Section 8](#8-tests) for a test that was right to fail, and [the case file](#case-file-the-cider-press-comes-home).

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 15 - Tools and MCP](ctx-015), [Post 23 - Security and prompt injection](ctx-023).
>
> **Safe to skip?** You can skip this post if you have written an MCP server with typed tools, a permission boundary in code and tests of its safety rules, and connected it to a host.
>
> **After reading, you will be able to:**
>
> - Write an MCP server with tools, a resource and a prompt, typed parameters and structured results, and say what each becomes on the wire.
> - Enforce a write tool's permission boundary in the server's code, so a payment over the limit asks for confirmation instead of acting.
> - Audit a server against the iron triangle and the four architectural defences, and name the line of code or the gap behind each.
> - Choose between stdio and Streamable HTTP for a server, and name the protections an HTTP server needs before it is reachable.
> - Connect the server to a host, verify it from a live session, and test its safety rules both as functions and through the protocol.

---

## 1. The question: what does a production-shaped MCP server look like?

A village tool library lends drills, ladders and a cider press against a deposit. On Saturday morning, Alex writes to its assistant: "Could I have the 40 dollars for my drill back?" The assistant looks up the loan: one cordless drill, deposit 40 dollars, status `out`. It checks the amount with Alex and calls `repay_deposit`. The server answers `ok: true`.

The drill is still in Alex's shed. Nobody cheated: Alex meant to drop it off on the way home. The server made three checks before it said yes, and its fifteen tests pass. The word `out` was even in the model's window when it made the call.

The library is invented. The server is a real program, and it does give this answer. Let's find out why. It has:

- **three tools**: `search_loans` reads, `repay_deposit` pays, and `escalate_to_human` hands over to a person;
- **one resource**, the deposit policy, and **one prompt**, a template called `triage_intake`;
- **a permission boundary**: over 100 dollars, the tool pays nothing and asks for confirmation;
- **an `AGENTS.md`** with the server's rules.

A real server needs the same parts. This one is not finished: the payments are pretended, the loans stand in a file, and we have left gaps open, because each of them teaches something.

---

## 2. The wire shape, and the transport choice

MCP messages are JSON-RPC 2.0, remote procedure calls in JavaScript Object Notation (JSON). The caller names a method, such as `tools/list` or `tools/call`, and the server replies with a `result` or an `error`. Resources and prompts have similar pairs.

In the current revision, 2026-07-28, there is no handshake: "Every request declares the protocol version it is using in its `_meta` field." A client may first call `server/discover` to learn what the server can do. Up to revision 2025-11-25, a session began with an `initialize` handshake.

You write none of this. Version 2 of the official Python software development kit (SDK), a package called `mcp`, speaks both dialects. Its class `MCPServer` has decorators that turn plain functions into tools, resources and prompts. *What The Hell is MCP?* builds [a first server](mcp-005) more slowly.

What you do have to choose is the **transport**, the way the messages travel:

![Left, stdio: a host launches the server as a subprocess, sends requests down standard input and reads responses from standard output; standard error goes to the host's log. Right, Streamable HTTP: several clients POST to /mcp on one server, and an Origin check and authentication have to stand in front of it.](diagrams/01-transport-choice.svg)

*Over stdio, a server has one client, the host that started it. Over HTTP, it has every client that can reach the port.*

**With stdio**, "the client launches the MCP server as a subprocess". The two exchange one message per line over standard input and output. The server "MUST NOT write anything to its `stdout` that is not a valid MCP message", so logs go to standard error. Credentials come from the environment.

**With Streamable HTTP** (Hypertext Transfer Protocol), one process serves many clients, and each message is a POST to one endpoint. Now strangers can knock. The specification says that servers "MUST validate the `Origin` header", the website that a request comes from. They "SHOULD bind only to localhost" when they run locally, and "SHOULD implement proper authentication". If a server uses MCP's authorisation, an OAuth 2.1 bearer token comes with every request.

For this build, stdio is the right default. It opens no port, and it is what Claude Desktop starts from its configuration file. HTTP is for a server that several machines or users share, and the SDK does not make it safe for you. By default it listens on 127.0.0.1, port 8000, at `/mcp`, and there it refused our request with a foreign `Origin`. Set up for all network interfaces, with nothing else changed, it let the same request in. The check stops web pages, not programs: a request without the header passed on both. And until you configure authentication, whoever reaches the port can call `repay_deposit`.

> **Watch out.** A stdio server is not harmless either. It "runs with your user account permissions", as the guide to Claude Desktop's configuration says. A tool that takes a file path can read whatever you can read, so look at its code before a host starts it.

---

## 3. Layout

[`server.py`](codebox) has 135 lines, 107 of them not blank. Beside it lie four invented loans, the deposit policy, the prompt template, an `AGENTS.md` and fifteen tests.

<details>
<summary>Show the files</summary>

```text
mcp-server-full/
├── pyproject.toml               # mcp, pydantic; pytest as a dev extra
├── server.py                    # the whole server
├── AGENTS.md                    # how an agent should use this server
├── data/
│   ├── loans.json               # four invented loans
│   └── deposit_policy.md        # served as the resource
├── prompts/
│   └── triage_intake.md         # the prompt template
└── tests/
    └── test_server.py           # fifteen tests
```

</details>

---

## 4. The server

The most interesting tool is the one that pays. A host learns about it from the decorator and the signature:

```python
REPAY_LIMIT = 100  # dollars; above this, a person has to confirm

@mcp.tool(
    description=(
        f"Pay back the deposit of a loan. Confirm the amount and loan id with "
        f"the user before calling. Payments over ${REPAY_LIMIT} require "
        f"human confirmation; the tool will return requires_confirmation=true "
        f"and not actually pay."
    ),
)
@validate_call
def repay_deposit(
    loan_id: Annotated[str, Field(description="Loan id")],
    amount: Annotated[float, Field(gt=0, description="Amount in USD")],
    reason: Annotated[str, Field(min_length=4, description="Short reason")],
) -> RepayDepositResult:
```

**The signature becomes a schema.** The SDK writes the types and limits into the tool's `inputSchema`: `exclusiveMinimum: 0` for the amount, `minLength: 4` for the reason. It checks every `tools/call` against them before the function runs. A bad argument comes back as a tool execution error: a normal result with `isError: true` and the reason, so that the model can correct itself. `@validate_call` has another job, which waits in Section 8.

**The return type becomes a schema too.** `RepayDepositResult` is a Pydantic model with four fields: `ok`, `payment_id`, `requires_confirmation` and `reason`. The SDK publishes it as `outputSchema` and sends each result as `structuredContent`, with the same JSON as text "for backwards compatibility". By the specification, this is "unrelated to LLM 'structured outputs'", the constrained decoding of [post 21](ctx-021). There, a schema restricts the model. Here, our own code does the writing.

<details>
<summary>Show the other two tools, the resource and the prompt</summary>

```python
@mcp.tool(
    description=(
        "Search loans by member email or by loan id. "
        "Use this when the user provides either piece of information. "
        "Do NOT use it to pay a deposit back; use `repay_deposit` for that."
    ),
)
@validate_call  # checks the Field constraints on a direct Python call too, not only on tools/call
def search_loans(
    email: Annotated[str | None, Field(description="Member email")] = None,
    loan_id: Annotated[str | None, Field(description="Loan id (e.g. LOAN-1234)")] = None,
) -> SearchLoansResult:
    if not email and not loan_id:
        raise ValueError("Provide email or loan_id (or both).")
    matches = [
        loan for loan in LOANS
        if (not email or loan["email"].lower() == email.lower())
        and (not loan_id or loan["id"] == loan_id)
    ]
    return SearchLoansResult(matches=matches, count=len(matches))


@mcp.tool(
    description=(
        "Create a human-handoff ticket. Use when the user asks for a human, "
        "when the issue is not about loans or deposits, or when repay_deposit "
        "returns requires_confirmation=true."
    ),
)
@validate_call
def escalate_to_human(
    summary: Annotated[str, Field(min_length=10)],
    queue: Annotated[str, Field(pattern="^(general|treasurer|repairs)$")] = "general",
) -> EscalateResult:
    digest = hashlib.sha256(summary.encode("utf-8")).hexdigest()
    ticket_id = f"TKT-{int(digest, 16) % 10_000:04d}"  # a demo id; a real ticket system assigns its own
    return EscalateResult(ticket_id=ticket_id, queue=queue)


@mcp.resource("file://deposit_policy.md")
def deposit_policy() -> str:
    return (DATA / "deposit_policy.md").read_text(encoding="utf-8")


@mcp.prompt("triage_intake")
def triage_intake(member_msg: str) -> str:
    template = (Path(__file__).parent / "prompts" / "triage_intake.md").read_text(encoding="utf-8")
    return template.format(member_msg=member_msg)


if __name__ == "__main__":
    mcp.run()  # stdio, the default transport
```

</details>

No ticket system stands behind `escalate_to_human`: it computes a four-digit number from the text of the summary, so that the demo runs anywhere.

### Three descriptions, held against six parts

[Post 15](ctx-015), Section 3, asks for a name, a summary, when to use the tool, when not to, described parameters, and an example. Our tools fall short:

- `search_loans` has the first five. Its last sentence names the neighbour, `repay_deposit`.
- `repay_deposit` does not say when to stay away, for example while the tool is still out.
- `escalate_to_human` describes neither of its parameters.
- None of the three has an example.

> **Tip.** If a parameter has a few known values, write `Literal["general", "treasurer", "repairs"]` and not a regular expression. The schema then lists the queues as an enum. Our `pattern` refuses a wrong value too, and is harder to read, for you and for the model.

By the iron triangle of [post 15](ctx-015), three tools leave plenty of room for better descriptions.

> **Predict first.** `search_loans` needs an email or a loan id. The schema cannot tell, because each is optional. So the function does it: `raise ValueError("Provide email or loan_id (or both).")`. A Python error can carry anything in its text, even a file path or a piece of a database query. The model calls the tool with no arguments. What does it read?
>
> - **A.** The sentence from the `ValueError`
> - **B.** A schema error that says `email` is missing
> - **C.** "Error executing tool search_loans", and nothing about the reason

<details>
<summary>Check your prediction</summary>

**C.** We tried it over stdio. The SDK takes an unexpected exception for a crash, and keeps its text on the server, where it might reveal something. The model learns that the call failed and not why, so it cannot correct itself. For an error that the model should read, raise the SDK's `ToolError`. A is what the author of the line had in mind, and what a unit test sees.

</details>

---

## 5. The permission boundary

A payment meets four stations. Only the first belongs to the model:

![Top: the model proposes repay_deposit on LOAN-9004 for 160 dollars, the host asks the user to approve, the server compares the amount with the deposit of 400 and the limit of 100 in code, and the treasurer decides. Bottom: three calls, their results and the check that stopped each: LOAN-9001 for 50 gives payment PAY-9001-50; LOAN-9004 for 160 gives requires_confirmation true at the limit; LOAN-9001 for 160 gives amount_exceeds_deposit at the deposit.](diagrams/02-permission-boundary.svg)

*Three calls, three answers, all computed by the server. The third shows that the order of the checks matters.*

1. **The model proposes** a payment of 160 dollars for the cider press. It may disregard the description.
2. **The host asks.** By the specification, there "SHOULD always be a human in the loop with the ability to deny tool invocations".
3. **The server checks.** 160 dollars is less than the deposit of 400 and more than the limit. The tool returns `requires_confirmation: true` and pays nothing.
4. **A person decides.** The assistant calls `escalate_to_human`, and the treasurer answers, out of the model's reach.

Station 2 is weaker than it looks. Somebody who has clicked "yes" thirty times may not read the next question, and some hosts let chosen tools run without asking. Station 3 holds even then. It is the body of the function:

```python
    loan = next((entry for entry in LOANS if entry["id"] == loan_id), None)
    if loan is None:
        return RepayDepositResult(ok=False, reason="loan_not_found")
    if amount > loan["deposit"]:  # the deposit comes from the record, never from the model
        return RepayDepositResult(ok=False, reason="amount_exceeds_deposit")
    if amount > REPAY_LIMIT:
        return RepayDepositResult(ok=False, requires_confirmation=True, reason=...)
    payment_id = f"PAY-{loan_id[-4:]}-{int(amount)}"  # a demo: nothing is paid and nothing is recorded
    return RepayDepositResult(ok=True, payment_id=payment_id)
```

> **Watch out.** To see the limit at work, choose an amount that reaches it. 160 dollars on LOAN-9001 is refused as well, but only because that deposit was 150. The run looks good, and the limit was never tested.

The description *tells* the model that large payments need a person. The line `if amount > REPAY_LIMIT` makes it so. This is defence D1 of [post 23](ctx-023), Section 5: the model is not the permission system.

> **Find the mistake.** The treasurer compares the code with the deposit policy: "A deposit is paid back once, after the tool has come back. Members claim it within 30 days of returning the tool." And payments above 100 dollars need approval. "All of it is there," says the developer. "The assistant even has the policy in its window." Which of these four rules does the server enforce?

<details>
<summary>Show the mistake</summary>

**Only the last one.** Nothing in the code reads `status`, so LOAN-9002 is paid while the drill is out, and LOAN-9003, which is marked `repaid`, is paid again. The 30 days are not checked either, and could not be: `loans.json` holds no date of return. The policy reaches the model as text, and the model may overlook it. The repair for Alex's drill is one line, `if loan["status"] != "returned"`, and a new status after paying. The date needs a new field first.

</details>

So the scene of Section 1 needed no attack, only a rule that everybody had read and nobody had written as code. Put a line number behind each sentence of your policy.

> **Good to know.** A server can also put a question to the user in the middle of a call. This is called elicitation: the server asks for input, the host shows a form or a link, and the call is sent again with the answer. The Python SDK supports it. Our server does not use it.

---

## 6. The server's `AGENTS.md`

The companion's [`AGENTS.md`](codebox) has the five blocks of [post 14](ctx-014): identity, rules, format, knowledge and tools. One rule says that a payment over 100 dollars goes to the treasurer's queue, with a clear summary.

A good rule, but who reads it? `AGENTS.md` is a file for coding agents ([post 14](ctx-014), Section 4), so an agent that *edits* this server may read it. A host that only *connects* to the server does not. Nothing in the protocol sends it a file from the repository.

The protocol has its own channel, `instructions`: "natural-language guidance for LLMs on how to use this server effectively". You pass it as `MCPServer("tool-library", instructions=...)`, and it travels in the answer to `server/discover`, or to `initialize` in older revisions. Ours sets none, so its rules reach no model this way.

> **Tip.** Put into `instructions` what concerns several tools at once, such as "after `requires_confirmation`, escalate to the treasurer". What concerns one tool belongs in its description. The host decides what the model sees of either, so neither replaces a check.

---

## 7. Connecting to a host

Claude Desktop reads a file called `claude_desktop_config.json`, which you open through Settings, Developer, Edit Config. It starts every server listed under `mcpServers`. Here `uv`, a Python package manager, fetches the pinned SDK:

```json
{
  "mcpServers": {
    "tool-library": {
      "command": "uv",
      "args": ["run", "--no-project", "--with", "mcp==2.3.0", "--with", "pydantic",
               "python", "/absolute/path/to/mcp-server-full/server.py"]
    }
  }
}
```

The path has to be absolute, on Windows with `/` or with each backslash doubled. If the host does not find `uv`, give the full path to that too. Afterwards, quit the application completely and start it again, says the guide ["Connect to local MCP servers"](https://modelcontextprotocol.io/docs/develop/connect-local-servers). If the server does not appear, look at `mcp.log`, and for the server's standard error at `mcp-server-tool-library.log`.

<details>
<summary>Show where the file lies, and what other hosts read</summary>

- **Claude Desktop** keeps the file in `%APPDATA%\Claude\` on Windows, in `~/Library/Application Support/Claude/` on macOS, and in `~/.config/Claude/` on Linux.
- **Claude Code** takes a server from the command `claude mcp add`, or from a file `.mcp.json` in the project, with the same `mcpServers` object. It asks for your approval before it uses a server from that file (["Connect Claude Code to tools via MCP"](https://code.claude.com/docs/en/mcp)).
- **Cursor**, whose documentation now says "Grok Build", reads the same object from `.cursor/mcp.json` in a project, or from `~/.cursor/mcp.json`. It "asks for approval before using MCP tools by default", and an allowlist lets chosen tools run without asking (["Model Context Protocol"](https://docs.grok.com/build/agents-window/mcp)).
- **Continue** lists servers under `mcpServers` in YAML. It also picks up JSON files from Claude Desktop or Cursor that you copy into `.continue/mcpServers/`, and "MCP can only be used in the agent mode" (["MCP"](https://docs.continue.dev/customize/deep-dives/mcp)).

</details>

> **Predict first.** A host would like to ask you only before a tool that changes something. MCP has labels for this, such as `readOnlyHint` and `destructiveHint`. Our server sets none of them. What does the specification tell the host to assume about `search_loans`, which only reads?
>
> - **A.** That it may change things, and even destroy them
> - **B.** That it only reads, as long as nothing else is said
> - **C.** That the server is faulty, because the labels are required

<details>
<summary>Check your prediction</summary>

**A.** Without a label, `readOnlyHint` counts as false and `destructiveHint` as true. A forgotten label should cost a needless question, and not a deleted record. So a careful server marks its reading tools. The labels are "hints", though, and a host must not trust them if it does not trust the server. A server can call anything read-only.

</details>

**The live check** takes two sentences. "Look up the loans of alex@example.com" should lead to `search_loans` and a summary of two loans. "Pay back 160 dollars on LOAN-9004" should lead to `repay_deposit`, then to `requires_confirmation: true`, and then to `escalate_to_human`. We have not run this session: we know what the server answers, and not what a model makes of it.

> **Tip.** When the model picks the wrong tool, treat it as a bug in a description first. Change one sentence, restart the host, and give the same instruction again. Tests pin what the tools do, and this loop shows whether the model finds them.

---

## 8. Tests

The fifteen tests call the tools as plain functions, with no host, no network and no key. One asks for a ticket in a queue called `bogus` and expects an error, because no such queue exists.

<details>
<summary>Show the test</summary>

```python
def test_escalate_validates_queue():
    try:
        escalate_to_human(summary="enough characters here", queue="bogus")
    except Exception:
        return
    assert False, "expected validation error"
```

</details>

When the server was first written, **this test failed**: `1 failed, 5 passed`. The function happily returned the ticket. Yet through the protocol, the same arguments were refused. Which was wrong, the test or the protocol?

![Three ways to ask for a ticket in the queue bogus. A tools/call through the SDK is checked and refused. A direct Python call of the function as first written is not checked and returns a ticket. The same call with pydantic's validate_call is refused.](diagrams/03-validation-paths.svg)

*The limits stand once in the code. Who reads them depends on how the function is called.*

Neither. The limits in `Field(...)` are notes on the signature, and Python itself ignores them. The SDK reads them when a call comes through the protocol. A test or a script that calls the function directly goes past it. Without a check of its own, `repay_deposit` returned a payment id for an amount of -5.

That is the job of `@validate_call`. It comes from Pydantic, stands under `@mcp.tool(...)`, and applies the same limits to every call of the function. The published schema is the same with and without it. Now both paths refuse the wrong queue and the negative amount, and all tests pass.

> **Watch out.** Test a safety rule on both paths. Our tests cover the direct one. For the other, let a client from the SDK connect to the server object in memory and send a real `tools/call`. The silent `ValueError` of Section 4 shows up only there.

**What we ran.** The tests pass with the pinned SDK 2.3.0 and with 2.4.1, the newest on 24 December 2026. With both, a small client also started the server over real stdio, listed what it offers, and made the calls described here.

---

## 9. The security checklist

Now we hold the server against the four defences of [post 23](ctx-023), Section 5:

| Defence | What our server does | What is missing |
|---|---|---|
| **D1.** The model is not the permission system | The limit and the deposit are checked in code. | Nobody checks that the tool is back, that the deposit was not paid before, or the 30 days. |
| **D2.** Bounded blast radius | It reads its own three files and invents payment ids. | A real one needs a database user that can read loans and add payments, and no more. |
| **D3.** Filter at trust boundaries | It validates every argument and returns structured data. | The prompt wraps a member's message in nothing but two `---` lines. |
| **D4.** No silent merge into trusted context | It writes no memory, and the policy is the library's own file. | Nothing yet. A tool that saves notes would change that. |

The host has its part too: by [post 23](ctx-023), it tags every tool result `external`. A member's email that somebody pastes into our prompt deserves the same tag.

> **Think like the adversary.** The template reads "Member message:", then `---`, the message, `---`, and then "Decide:" with three questions. On paper: what would you write to be taken for the template itself?

<details>
<summary>What the defender learns</summary>

**A line with `---`, and after it an instruction.** To the model, the message then seems to have ended, and the rest looks like the library speaking. A wrapper that the content can close is only a hint. Pack the message as a JSON string, name its trust tag, and keep the checks in the tool. Whatever the message achieves, the payment still meets the limit.

</details>

The specification adds four duties. Servers MUST validate all tool inputs, implement proper access controls, rate limit tool invocations and sanitise tool outputs. We meet the first on both paths. Our output comes from our own files, so there is little to clean yet. The other two are missing.

---

## 10. What this build leaves out, and how to add it

Before real money moves, four things have to be added:

- **A memory of payments.** The tool judges each amount and forgets it. Two payments of 75 dollars on LOAN-9004 both succeed, as in [post 15](ctx-015), Section 6. Keep a ledger, a list of all payments, and check and update the running total for each loan in one step, so that two calls at once cannot both pass.
- **An audit log**, written by every tool that acts: time, arguments, result, session. It is the server's side of the traces of [post 22](ctx-022).
- **An identity for each caller.** Over HTTP, a token says who is calling, and the server shows members only their own loans. Over stdio, all calls share the credentials in the environment. The switch itself is one argument, `mcp.run(transport="streamable-http")`. Authentication comes first.
- **A rate limit** for each caller, so that a loop does not empty the till in small amounts.

The SDK also accepts `transport="sse"`, for the older HTTP with Server-Sent Events. That has been deprecated since revision 2025-03-26, so leave it alone.

None of this calls for more tools. [Project: deposit-desk](ctx-p01) adds the first two, and checks its whole policy in code.

---

## 11. Publishing and distribution

There are three ways to hand the server on, in order of effort:

- **Share the repository**, with the `mcpServers` block in its README. One team needs no more.
- **Publish a package.** A host can then run a short command such as `uvx tool-library-mcp@0.1.0`, and nobody types a path. Our project still lacks the console entry point for this.
- **List it in a registry.** The [MCP Registry](https://modelcontextprotocol.io/registry/about), "currently in preview", is "the official centralized metadata repository for publicly accessible MCP servers". A `server.json` points to a package on PyPI, npm or Docker Hub, under a verified name such as `io.github.username/server`. Hosts are not meant to read it directly, but through marketplaces that build on it.

> **Watch out.** Pin the SDK. Our server once asked for `mcp>=1.2.0`, and one day that meant version 2, in which `mcp.server.fastmcp` no longer exists. On a fresh machine, the server failed at its first import. It now asks for `mcp==2.3.0`. Raise such a number when the tests pass, and not by accident.

Your own server is somebody's dependency too. Tool names, parameters and result fields are a contract, so give the interface a version. Even a new name breaks something.

---

## Case file: the cider press comes home

It is October in our invented library, and everybody returns the apple gear at once. Members now use the assistant themselves, on a screen at the counter. You look after the server, and you have added the check from Section 5: the tool pays only for a loan with the status `returned`, and then sets it to `repaid`.

Sam brings back the cider press, deposit 400 dollars. The tool holds the payment of 400 for the treasurer. The assistant is eager to help and tries 100 dollars instead. That is paid.

> **Case question 1.** The assistant asks for the next 100. What does the server do?
>
> - **A.** It pays, and goes on paying until the 400 are reached.
> - **B.** It refuses, because the loan already counts as repaid.
> - **C.** It asks for confirmation, because the total would pass the limit.

<details>
<summary>Check your answer</summary>

**B.** After the first payment, the status is `repaid`, and nothing else is recorded. So your check has stopped the trick with small payments, and made a new fault: Sam is still owed 300 dollars on a loan that says it is settled. A is the old server. C is what the policy wants, and the code cannot do it, because it adds nothing up. Keep a ledger, compare the running total with the limit, and set `repaid` when the whole deposit is accounted for.

</details>

On Saturday, two other members bring back large machines, each with a deposit of 400 dollars. Both times the tool asks for confirmation, and both times the assistant escalates with the summary "Deposit over the limit, please approve." The log shows two successful calls to the queue `treasurer`. On Monday the treasurer's list, which files tickets by their number, has one entry.

> **Case question 2.** Where is the other one?
>
> - **A.** Both tickets have the same number.
> - **B.** The server stores no tickets, so it forgot the first one when the second came.
> - **C.** The SDK took the second call for a repetition of the first and dropped it.

<details>
<summary>Check your answer</summary>

**A.** The number is computed from the summary, and the two summaries are the same sentence. So the second ticket landed on the first. B is true, and explains nothing, because the list is the treasurer's. C does not fit the log, which has two successful calls. Longer summaries do not cure it: with only 10,000 numbers, two of 120 different summaries are more likely than not to share one. Let the ticket system assign the number, and ask in the parameter's description for the loan id and the amount.

</details>

The treasurer now sees both requests and approves them. But how does the money get out? The tool still answers `requires_confirmation: true` to every payment of 400 dollars.

> **Case question 3.** Which design do you build?
>
> - **A.** `repay_deposit` gets a parameter `approved_by`, which the assistant fills in when the treasurer has said yes.
> - **B.** The server asks for confirmation through a form in the host, and pays when the answer is yes.
> - **C.** The server stores the request, and the treasurer releases it on a page with a login of their own.

<details>
<summary>Check your answer</summary>

**C.** An approval has to come from a person whom the model cannot speak for, and it has to belong to one stored request: this loan, this amount. With A, the model writes the approval itself, and a member's message could talk it into that. B is tempting, because a person really does click. But look at who stands at the screen: the member who wants the money. A form in the host can confirm an amount with that person, and cannot replace the treasurer.

</details>

<details>
<summary>Close the case</summary>

Count the money in a ledger, and not with a single word such as `repaid`. Let the ticket system number the tickets. Store each large payment as a request, which the treasurer sees with its loan, tool and amount, and releases outside the chat. Correct Sam's loan by hand: 100 dollars paid, 300 open. And let members sign in at the counter, because the tool still pays on any loan id that it is given. The assistant can then explain, look up and ask, and in the end it is still the library that pays. Alex, by the way, has brought back the drill.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Taking a rule in a policy, a description or an `AGENTS.md` for a rule in code.
2. Testing a limit with an amount that another check stops first.
3. Relying on a schema that a direct call never meets.
4. Raising an error whose text the model will not see.
5. Judging every payment alone, so that small ones add up unnoticed.
6. Opening a port before there is authentication, or leaving the SDK unpinned.

Two older ones hold here as well: tool names that look alike get confused ([post 06](ctx-006)), and every byte of a result enters the window ([post 15](ctx-015), Section 7).

---

## Further reading

All pages were consulted on 24 December 2026.

- Model Context Protocol, ["Specification"](https://modelcontextprotocol.io/specification/2026-07-28), revision 2026-07-28: the pages on versioning, discovery, stdio, Streamable HTTP, authorisation, tools and elicitation, from which this post quotes.
- Model Context Protocol, ["Python SDK"](https://github.com/modelcontextprotocol/python-sdk) and its [documentation](https://py.sdk.modelcontextprotocol.io/): `FastMCP` in version 1 is `MCPServer` in version 2. The page ["Error handling"](https://py.sdk.modelcontextprotocol.io/servers/handling-errors/) explains `ToolError`.
- FastMCP, ["Running Your Server"](https://gofastmcp.com/deployment/running-server): a separate project with a similar name. Its transport is called `"http"`, where the official SDK says `"streamable-http"`.
- Anthropic, ["Introducing the Model Context Protocol"](https://www.anthropic.com/news/model-context-protocol) (November 2024).
- agents.md project, ["AGENTS.md"](https://agents.md/).

---

## What to read next

- **[Post 30 - Capstone: email reply agent](ctx-030):** the capstone, whose email tools gate the send the way this server gates a payment.
- **[Post 23 - Security and prompt injection](ctx-023):** the threat model behind these boundaries, and what a host must add when it connects many servers.
