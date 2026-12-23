# 13 - Isolate strategies

> **TL;DR.** When one context window gets crowded, you can hand part of the work to a second one: a sub-agent that reports back, or a tool whose noise stays outside. Splitting sounds tidy, and it can produce two confident answers that contradict each other. We work out which tasks survive a split, what to write down before you hand one over, and what it costs. Prompt caching changes that last answer more than we expected.

![A parent window of 26 tokens sends a typed task to a worker window, which fills with three test-runner calls and their logs, 9 messages and 1,418 tokens. Only a validated result returns, and the parent grows by 33 tokens; none of the 85 log lines reaches it.](diagrams/01-subagent-isolation.svg)

*The worker's window holds the noise, the parent's the answer. Counts printed by [`orchestrator.py`](codebox).*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Split only what has a clean contract.** The input is fully specified, the output has a known shape, and the work needs nothing from the parent along the way.
- **The parent's window stays small.** In our example, a worker reads 1,418 tokens of test runs, and the parent grows by 33.
- **A prompt asks, and code enforces.** Check each reply against a schema, and check too that it covers the whole task.
- **A noisy tool needs no second agent.** A small wrapper keeps a log of 2,385 tokens on disk and returns 38.
- **Splitting a one-shot job costs more.** Without caching, splitting a long loop costs less: 0.3960 dollars against 0.9960 in our example.
- **With prompt caching, that saving is gone.** One agent then costs 0.1839 dollars and the split design 0.2017. What remains is the smaller window, until the loop gets longer.
- **Let many read and one write.** Agents that write in parallel make decisions that collide.

**Have ten minutes?** Read [Section 3](#3-when-to-isolate-and-when-not-to) for the test, [Section 8](#8-the-cost-arithmetic) for the bill, and [the case file](#case-file-six-trenches-one-report) to use both.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 07 - Write, select, compress, isolate](ctx-007).
>
> **Safe to skip?** Yes, if you can write a sub-agent's input and output contract, build a sandbox wrapper, and compare the token cost of a fan-out with that of a single agent.
>
> **After reading, you will be able to:**
>
> - Decide whether a task should be isolated by testing its input contract, its output contract and its independence from the parent's state.
> - Specify the input and output contracts of a sub-agent, and validate its result against the output contract before the parent uses it.
> - Choose among sequential, fan-out and fan-in, and supervisor topologies, and say which of them leave the next step to the model.
> - Keep noisy tool output out of the window with a sandbox that returns only the fields the model needs.
> - Work out the token cost of an isolated design against a single agent, and say when isolation lowers the bill and when it raises it.

---

## 1. The question: when is one window not enough?

At an archaeological dig, which we invented, an assistant writes the season's report. On page 9, the wall in trench 2 is Roman. On page 20, the same wall, where it runs on into trench 3, is medieval.

Nobody was careless. The assistant had started one helper for each trench. One read about a fourth-century coin beside the wall, the other about a thirteenth-century jug. Each date was sensible, and neither helper knew of the other.

Why split the work at all, then? Because a window comes under strain when the conversation is long, the toolbox large, and the tools noisy, and writing, selecting and compressing help less and less while all the work shares it. [Post 06](ctx-006) lists isolate among the fixes for two failures of an overloaded window, lost-in-the-middle and tool-storm. Isolation gives each piece of work its own window, tools and budget.

Anthropic's article ["How we built our multi-agent research system"](https://www.anthropic.com/engineering/built-multi-agent-research-system) (June 2025) measured what that can bring. On an internal research evaluation, Claude Opus 4 leading Claude Sonnet 4 sub-agents outperformed a single Claude Opus 4 agent by 90.2%. In the same company's data, agents use about 4 times more tokens than chats, and multi-agent systems about 15 times more.

> **Predict first.** A single agent answers a research question for one dollar. By these averages, and at the same price per token, what does a multi-agent system spend on it?
>
> - **A.** About one dollar, because the same work is only shared out
> - **B.** About 15 dollars
> - **C.** Almost 4 dollars

<details>
<summary>Check your prediction</summary>

**C.** Both numbers compare with a chat, so divide them: $15 / 4 = 3.75$. Answer B takes the chat for the single agent. Answer A forgets that every helper reads its own instructions, searches on its own and reports back. These are averages over one company's use, not a forecast for your task.

</details>

Better answers and a larger bill arrive together.

---

## 2. The pattern: sub-agents

A **sub-agent** is a model call, or a loop of calls, that a parent agent launches with three things scoped:

- an **input:** a focused task and the data it needs;
- a **toolkit:** only the tools this sub-task uses;
- an **output contract:** the shape of the result the parent expects.

The parent sees what it sent and what came back. The tool calls, retries and long documents in between live and die in the sub-agent's window. If it tries seven hypotheses, the parent reads only the one that worked.

In Claude Code, each sub-agent "starts with a fresh, isolated context window" ([documentation](https://code.claude.com/docs/en/sub-agents), consulted 23 December 2026). In the [Agent SDK](https://code.claude.com/docs/en/agent-sdk/subagents), "only its final message returns to the parent".

[`orchestrator.py`](codebox) shows the pattern without a framework. A release agent hands a test run to a **worker**, a sub-agent with one assigned job. The worker runs three files with 75 tests, whose verbose logs fill its window. Its model is a scripted stand-in. The token counts use OpenAI's `o200k_base` encoding; Claude's differ. The parent's own call is not counted.

```text
worker window: 9 messages, 1418 tokens (3 test logs, 85 log lines)
parent window: 26 tokens before the call, 59 after (+33)
returned to the parent: {"passed": 73, "failed": ["tests/test_db.py::test_migration_rollback", "tests/test_auth.py::test_token_expiry"]}
log lines in the parent window: 0
a prose reply is rejected by the contract check: JSONDecodeError
```

---

## 3. When to isolate (and when not to)

[Post 07](ctx-007) gave the rule:

**Isolate when the sub-task has a clean input contract and a clean output contract. Do not isolate otherwise.**

A clean contract means three things at once:

1. **The input is fully specified.** If the sub-agent has to ask the parent, the round trips can cost more than the split saves.
2. **The output is structured and finite.** The parent knows the shape of the result: a JavaScript Object Notation (JSON) object, a list of titles, a single number. "A conversation" is not a result.
3. **The work is self-contained.** The sub-agent does not need the parent's evolving state, or what another sub-agent is finding out right now.

The dig's two helpers failed the third test. Five more tasks:

| Task | Isolate? | Why |
|---|---|---|
| "Find the three most relevant papers and return their titles and digital object identifiers" | **Yes** | Input clear, output structured, self-contained |
| "Read this 200-page contract and return a summary" | **Yes** | Input clear, output bounded; the source never needs to enter the parent's window |
| "Run the test suite and return pass or fail and the failing tests' names" | **Yes** | Large tool output, small result |
| "Help me think through the architecture of this feature" | **No** | No clean output contract; the value is the conversation |
| "Decide whether to escalate this ticket" | **Borderline** | Yes if the escalation rules are written down; no if only the parent knows the context |

Split a task that fails the test, and the parent has to send its context again: you can pay twice for a worse answer.

> **Watch out.** Do not split because the architecture drawing looks better. On a task that one window holds, three sub-agents bring extra instructions, an extra call to merge the results, and perhaps no better answer.

---

## 4. The three topologies

Who runs when? This series uses three wirings.

![Three panels: a sequential chain of workers A, B and C; a parent fanning out to N parallel workers whose results a merge step combines; and a supervisor exchanging calls with three workers in a loop. The first two are marked as workflows with the flow in code; under the third, the model picks the next step.](diagrams/02-three-topologies.svg)

*In the first two, you write the control flow. Only the supervisor hands the next step to the model.*

**Sequential pipeline.** A's output is B's input, and B's output is C's. It fits clear hand-offs: parse, then analyse, then format. The risk is latency, because every step waits for the one before. In return, each stage can be logged and audited on its own.

**Fan-out and fan-in (map-reduce).** A parent issues *N* sub-tasks of the same kind in parallel, and a merge step combines the partial results. It fits "do this for each of these": research three competitors, summarise each chapter, review ten files. You wait for the slowest worker, and the token cost grows linearly with *N*. The merge step is where the bugs collect, because only there do the results meet.

**Supervisor and workers.** A supervisor model decides, call by call, which worker to use next and how to combine the results. It fits problems where finding the parts is itself part of the work: agentic research, complex coding tasks, long support sessions.

> **Watch out.** Without a careful prompt, a supervisor does every worker's job itself. Told to delegate a patch, it writes the patch in its own window, and the split buys nothing.

Anthropic's ["Building Effective AI Agents"](https://www.anthropic.com/engineering/building-effective-agents) (December 2024) draws a line here. In a **workflow**, models and tools follow predefined code paths, which is predictable. In an **agent**, the model directs its own process, which is flexible and harder to bound.

The first two topologies are workflows; the article calls them prompt chaining and parallelisation by sectioning. The supervisor is where the model starts choosing the next step. The article's nearest pattern, orchestrator-workers, is still a workflow. A supervisor that loops until it judges the task finished is an agent.

Like the article, we recommend the simplest solution possible: **start with a sequential or fan-out design**, and use a supervisor only when the split cannot be planned ahead.

> **Watch out.** Sub-agents that start sub-agents can turn minutes into an hour, and burn a day's budget unnoticed. Cap depth and spend in code, not in a prompt. By default, Claude Code allows three layers, and its Agent SDK sets no spending limit.

---

## 5. Designing the contract

A sub-agent's prompt is half specification and half guard-rail. It names the task, the inputs, the tools and the shape of the reply, and says what to return when something is missing or the budget runs out.

<details>
<summary>Show a prompt skeleton that travels well</summary>

```text
You are the {role} sub-agent.

Your task: {one paragraph, no ambiguity}.

Inputs you will receive:
- {input 1}: {type, format, example}
- {input 2}: {type, format, example}

You have access to the following tools:
- {tool 1}: {when to use}
- {tool 2}: {when to use}

You MUST return a JSON object of the form:
{ "key1": <type>, "key2": <type>, "confidence": <0..1> }

Constraints:
- Do not ask clarifying questions; if the input is insufficient, return
  { "error": "<what is missing>" }.
- Do not return prose outside the JSON object.
- If you cannot complete the task within {budget} tool calls, return
  { "error": "budget_exhausted", "partial": <best effort> }.
```

</details>

First designs are weakest in those last constraints: a sub-agent that may return prose, or exceed its budget, sometimes will. And a prompt only asks, while code enforces. So the other half of the contract is a check before the parent uses the reply. In [`orchestrator.py`](codebox) both halves take a few lines:

```python
@dataclass(frozen=True)
class TestTask:  # the input contract: everything the worker needs, and nothing else
    paths: list[str]


@dataclass(frozen=True)
class TestReport:  # the output contract: structured and finite
    passed: int
    failed: list[str]


def validate(raw: str) -> TestReport:
    """Check the worker's reply against the output contract before the parent uses it."""
    data = json.loads(raw)  # a prose reply fails here
    ok = (isinstance(data, dict) and set(data) == {"passed", "failed"}
          and type(data["passed"]) is int and isinstance(data["failed"], list)
          and all(isinstance(name, str) for name in data["failed"]))
    if not ok:
        raise ValueError("the reply does not match the output contract")
    return TestReport(data["passed"], data["failed"])
```

The last line of the output in Section 2 is this check at work: it rejects "All tests passed except two, see above." A schema library (Pydantic, Zod, JSON Schema) does the same job at scale. A regular expression over free prose works until a sub-agent phrases its answer differently. Then the parent acts on half a result, without an error.

> **Find the mistake.** The next night, the worker runs the same three files and replies `{"passed": 55, "failed": []}`. `validate` accepts it. The developer reports: "The reply is validated, and nothing failed. Release 2.4 can ship."

<details>
<summary>Show the mistake</summary>

**The suite has 75 tests, and only 55 are accounted for.** Perhaps one file crashed before its 20 tests could start. The check compared the shape of the reply with the contract, and the shape is perfect. The contract lacks a field that shows how much of the task was done, such as the number of tests found in each file, and an `error` field for a file that did not run. Then the parent can compare the report with what it asked for.

</details>

---

## 6. The pattern: sandboxing

Isolation does not always need a second agent. **Sandboxing** means: **run the tool somewhere whose noisy output never enters the model's window.** This is output-scoping. The security sense, containment and privilege separation, belongs to [post 23](ctx-023).

`npm install` prints pages of progress lines and warnings, and the model needs one fact (it succeeded) or three (it failed, the failing package, the failing line). `git log`, `pytest -v` and `kubectl logs` are much the same. Pass them on whole, and a few calls fill the window and push the question towards the middle.

So the agent's tool runs the command in a child process. Its standard output and error go to a file, kept for debugging, and a small wrapper returns only the fields the model needs. This one is from [`sandbox.py`](codebox):

```python
def run_sandboxed(cmd, log_path):
    """Run cmd, keep the full output in log_path, and return the few fields the model needs."""
    proc = subprocess.run(cmd, capture_output=True, text=True)
    log_path.write_text(proc.stdout + proc.stderr, encoding="utf-8")
    lines = proc.stdout.splitlines()
    return {"ok": proc.returncode == 0, "exit_code": proc.returncode,
            "warnings": sum(line.startswith("warn") for line in lines),
            "summary": lines[-1] if lines else "", "log": log_path.name}
```

On a stand-in command that prints an install log and installs nothing, it gives:

```text
full log: 133 lines, 2385 tokens (kept in install.log)
returned to the model: {"ok": true, "exit_code": 0, "warnings": 12, "summary": "added 120 packages in 8s", "log": "install.log"}
38 tokens, 63 times fewer than the full log
```

![A wrapper captures the 133 lines, 2,385 tokens, that a child process prints. It writes them all to install.log on disk and passes a five-field result of 38 tokens, 63 times fewer, into the model's window.](diagrams/03-sandbox-wrapper.svg)

*For the model, the rest of the log does not exist. For a human, it is one file away.*

> **Predict first.** Now the install fails. The command prints its usual line for package 57 to standard output, then writes `error: pkg-058 not found` to standard error, and exits with code 1. What does this wrapper tell the model?
>
> - **A.** That it failed, with the line about package 57 as the summary
> - **B.** That it failed, with the error message as the summary
> - **C.** The full log, because the run failed

<details>
<summary>Check your prediction</summary>

**A.** `summary` is the last line of `proc.stdout`, and the error went to `proc.stderr`. The message is safe in the log file, but the model learns only that something went wrong after package 57. It will probably try again, or guess. The wrapper was designed for the good day.

</details>

> **Tip.** Design a wrapper from its failures. For each way the command can go wrong, return the fact that the model needs for its next step.

The pattern generalises. A code interpreter can return the value without the print stream, a web fetch the text without the markup, a database query the rows without the connection chatter.

---

## 7. Memory across isolated agents

What one agent learned, another may need. There are two good ways to pass it on:

- **Shared external memory.** The sub-agent reads the parent's memory store ([post 16](ctx-016)) and writes its findings there, naming itself as the source. This suits what any later call can use.
- **Hand-back summary.** The output contract gets a field of two or three sentences on what was learned, for the parent's own memory or scratchpad. This suits facts that matter only for this task.

Do not hand over the whole conversation "to be safe". The sub-agent inherits the clutter, and every delegation costs more as the conversation grows.

> **Good to know.** A **fork** in Claude Code inherits the entire conversation, for tasks where any other sub-agent "would need too much background to be useful". It reads the parent's prompt cache, so the background comes at a discount, and its tool calls stay out of the parent's window. What it does not get is a clean window.

---

## 8. The cost arithmetic

Does isolation lower or raise the bill? [`isolation_cost.py`](codebox) works out two cases with illustrative sizes. There are five independent pieces of work, and every window starts with a **preamble**, system prompt and tools, of 2,000 tokens. Prices are those of Claude Sonnet 5.6, 2 dollars per million input tokens and 10 per million output tokens (["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing), consulted 23 December 2026), at first without caching.

<details>
<summary>Show the function that counts an agent loop</summary>

```python
def loop(prefix, steps, step_out, result, final_out):
    """Input and output tokens of one agent loop that re-reads its whole window on every call.

    The window starts at prefix tokens. Each of the steps is a model call that writes a step_out-token
    tool call and gets back a result-token tool result; one last call writes final_out tokens.
    """
    calls = steps + 1
    tokens_in = sum(prefix + c * (step_out + result) for c in range(calls))
    tokens_out = steps * step_out + final_out
    return tokens_in, tokens_out
```

</details>

**One shot.** Each piece is an 8,000-token document, pasted into the prompt. One agent reads the preamble and all five, $2{,}000 + 5 \times 8{,}000 = 42{,}000$ tokens, and writes 1,000. Five workers read the preamble and one document each, $5 \times 10{,}000 = 50{,}000$ tokens, and write 1,000 each. A merge call reads the preamble and the five answers, 7,000 tokens, and writes the final 1,000.

**Agent loop.** Each piece needs four tool calls of 100 tokens that return 2,000 tokens each. Every call reads the whole window again. One agent makes all twenty calls in one window. Or each worker makes its four and returns 300 tokens, while the parent, here called the orchestrator, makes five delegate calls, one after another, and reads each result.

![Bars of input tokens. One shot: one agent 42,000; orchestrator and workers 57,000, the workers 50,000 and the merge 7,000. Agent loop: one agent 483,000; orchestrator and workers 173,000, the workers 155,000 and the orchestrator 18,000. Illustrative sizes. Without caching on Claude Sonnet 5.6, the dollars are 0.0940 against 0.1740 and 0.9960 against 0.3960.](diagrams/04-isolation-cost.svg)

*The split adds tokens to the one-shot job and takes most of them out of the loop.*

For the one-shot job, isolation costs almost twice as much, 0.1740 dollars against 0.0940, because it only adds preambles and a merge. In the loop it costs well under half, 0.3960 against 0.9960. When the single agent works on the fifth piece, every call re-reads the sixteen tool results of the four finished ones. A worker reads only its own.

So far each call pays the full price for everything it reads. With **prompt caching** ([post 05](ctx-005)), a call writes its new tokens to the cache at 1.25 times the input price, and reads the rest of the window back at 0.05 times.

> **Predict first.** We turn on caching in the loop case, and no window can read another's cache. Which design is cheaper now?
>
> - **A.** Still the workers, by more than half, because both designs get the same discount
> - **B.** The single agent, by a little
> - **C.** The workers, by even more, because small windows are cheaper to cache

<details>
<summary>Check your prediction</summary>

**B.** The single agent's trouble was re-reading, and re-reading is what the cache makes cheap. It writes 44,000 tokens once and reads 439,000 at a twentieth of the price. The split design writes more, 56,000 tokens, because it has six preambles and passes results on. It reads only 117,000, but at that price the difference is worth little, and it writes 2,000 tokens more output.

</details>

| Agent loop on Claude Sonnet 5.6, cached | Dollars |
|---|---|
| One agent | 0.1839 |
| Orchestrator and workers | 0.2017 |
| The same, when the workers can share one cached preamble | 0.1825 |

<details>
<summary>Show the script's output</summary>

```text
one shot
  one agent                  42000 in  1000 out  0.0940 dollars
  orchestrator and workers   57000 in  6000 out  0.1740 dollars
agent loop
  one agent                 483000 in  3000 out  0.9960 dollars
  orchestrator and workers  173000 in  5000 out  0.3960 dollars
agent loop, with prompt caching
  one agent                 0.1839 dollars
  orchestrator and workers  0.2017 dollars
  workers share a preamble  0.1825 dollars
the same, by pieces of work     one agent  split
   7 pieces                      0.2750  0.2767
   8 pieces                      0.3256  0.3142
  20 pieces                      1.1946  0.7678
```

</details>

Sharing takes identical tools and system prompts, and workers that start together must wait until the first begins its answer. Even then it is a tie. From eight pieces on, the split is cheaper again; with twenty, by about a third. What caching never changes is the window. At its last call the single agent works with 44,000 tokens, a worker with 10,400. **In a cached loop of this size, split for the smaller window, and not for the bill.**

> **Watch out.** These sums leave out thinking, which is billed as output, so both designs cost more in reality. The split makes 31 calls against 21, so it has more occasions to think.

The sums also hold the amount of work fixed, and real systems do not: remember Section 1. **Good sub-agent design is largely good input scoping.** If every sub-agent needs the whole conversation, the problem does not split cleanly.

> **Tip.** A split lets you choose a model for each window, for example a cheaper one for extraction. Test the quality first ([post 20](ctx-020)).

---

## 9. The steelman: "Don't Build Multi-Agents"

A steelman is the strongest form of the opposing argument. Walden Yan of Cognition, the team behind the Devin coding agent, published ["Don't Build Multi-Agents"](https://cognition.com/blog/dont-build-multi-agents) in June 2025. It rests on two principles:

- **"Share context, and share full agent traces, not just individual messages."** A trace is the full record of what an agent did. In the essay's example, a Flappy Bird clone is split in two. One sub-agent builds a background in the style of another game, the other a bird that moves nothing like the original, and the agent that combines them inherits both misunderstandings.
- **"Actions carry implicit decisions, and conflicting decisions carry bad results."** Two sub-agents at work at once make assumptions that the other cannot see: the wall with two dates. In 2025, the essay concludes, "running multiple agents in collaboration only results in fragile systems."

It recommends a single-threaded, linear agent, in which every action sees all decisions before it. For very long tasks, a model compresses the history into its key details. Claude Code's sub-agents of June 2025 fitted the principles: they usually answered a question rather than wrote code, and never worked in parallel with the main agent. Today they can run in the background while it goes on.

Anthropic's research article agrees from the other side: domains in which agents need the same context, or depend on each other in many ways, are a poor fit, and most coding tasks have fewer truly parallel parts than research.

In April 2026, Yan followed up with ["Multi-Agents: What's Actually Working"](https://cognition.com/blog/multi-agents-working). In one pattern, a second agent reviews the code of the first.

> **Predict first.** How much of the coding agent's context did the reviewer get when this worked best?
>
> - **A.** None of it beforehand
> - **B.** The full trace, as the first principle asks
> - **C.** A summary of the main decisions

<details>
<summary>Check your prediction</summary>

**A.** The article reports that it worked best when the two "do not share any context beforehand". The reviewer has to reason backward from the code, so it can question what the coder took for granted, and its window is short. The coder, which has the full context, then decides which of the reported problems to act on. This is one company's experience with its own product. It also passes our test: a finished change goes in, a list of problems comes out.

</details>

For swarms of agents that write in parallel, the follow-up says, the old objection still holds. What works is a narrower class, in which several agents contribute intelligence "while writes stay single-threaded".

So the two sides agree more than they conflict. Isolate where the contract is clean (a document summary, a test run, a scoped search), and keep the shared, evolving reasoning in one agent. The default is one agent, and a split needs a reason.

> **Watch out.** A "critic", a "writer" and a "researcher" with no contracts between them make a team of personalities. It demos well, and then the critic and the writer undo each other's changes.

---

## Case file: six trenches, one report

Our invented dig, one year later: six trenches, each with a notebook of 30,000 tokens, and walls that run from one into the next. The plan on your desk: six helpers in parallel each read one notebook and write that trench's chapter, and a merge call puts the chapters together.

> **Case question 1.** Which change do you ask for?
>
> - **A.** Every helper also gets the assistant's whole conversation, so that all share the same context.
> - **B.** The merge call gets an extra instruction: "Resolve all contradictions."
> - **C.** The helpers return lists of finds and layers, and one agent writes all six chapters.

<details>
<summary>Check your answer</summary>

**C.** Reading a notebook is self-contained, and dating a shared wall is not. With C, whoever decides the date has the coin and the jug in the same window. In B, the merge call sees two finished chapters. It can notice the quarrel, but the evidence may never have reached it. In A, the conversation tells no helper what another is reading at this moment.

</details>

You try the new plan on two trenches: "List the important finds, with their layers." One helper returns 140 rows, down to the last roof tile. The other returns three coins. Both replies match the schema.

> **Case question 2.** What do you repair?
>
> - **A.** The output contract: add a confidence value to each row
> - **B.** The input contract: say which finds belong in the list
> - **C.** The second helper: give it a stronger model

<details>
<summary>Check your answer</summary>

**B.** "Important" is a question in disguise, and each helper answered it alone. The input was not fully specified, so write the rule down: every coin, every datable vessel, anything beside a wall. A stronger model would have to guess as well, and a confidence value tells you how sure a helper is of its rows, not which rows it left out.

</details>

Now the bill, on Claude Sonnet 5.6 without caching. Each helper makes one call: 32,000 tokens in, 1,000 out, 0.074 dollars. The writer reads 8,000 tokens and writes 6,000, for 0.076. Together that is 0.52 dollars. One agent that read everything in one call and wrote the report would cost 0.424.

> **Case question 3.** Which change saves the most?
>
> - **A.** Run the helpers on Claude Haiku 5.5, at 0.10 and 0.50 dollars per million tokens.
> - **B.** Ask the writer for a report of half the length.
> - **C.** Cache the 2,000-token preamble that the helpers share.

<details>
<summary>Check your answer</summary>

**A.** The six helpers together read 192,000 tokens and write 6,000, so they fall from 0.444 dollars to about 0.022. Half a report saves $3{,}000 \times 10 / 10^6 = 0.03$. The cached preamble saves less than 0.02, because the notebooks are the bulk of the input, and each is read only once. First check on one notebook that the cheaper model finds what you find.

</details>

<details>
<summary>Close the case</summary>

Sign the changed plan: six helpers read, one agent writes, and the task says which finds count. Let each helper also list the pages that it could not read, so that they do not pass for a trench without finds. On Sonnet throughout, the split costs more than one agent, and you would pay for a cleaner window. With Haiku as the reader it costs about 0.10 dollars, if the quality holds. And the wall gets one date, or an honest sentence saying that the evidence disagrees.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Splitting a task without a clean contract, or for the sake of the drawing.
2. Taking a well-formed reply for a complete one.
3. Building a supervisor where a pipeline would do.
4. Leaving depth and budget to a prompt.
5. Assuming that a split saves money in a cached loop.
6. Letting several agents write what has to agree.

---

## Further reading

- Anthropic Engineering, ["Building Effective AI Agents"](https://www.anthropic.com/engineering/building-effective-agents) (December 2024): the patterns of Section 4.
- Anthropic Engineering, ["How we built our multi-agent research system"](https://www.anthropic.com/engineering/built-multi-agent-research-system) (June 2025): sub-agents in production.
- Cognition (Walden Yan), ["Don't Build Multi-Agents"](https://cognition.com/blog/dont-build-multi-agents) (June 2025) and ["Multi-Agents: What's Actually Working"](https://cognition.com/blog/multi-agents-working) (April 2026).
- Anthropic, Claude Code documentation, ["Create custom subagents"](https://code.claude.com/docs/en/sub-agents) and ["Subagents in the SDK"](https://code.claude.com/docs/en/agent-sdk/subagents) (both consulted 23 December 2026).
- Anthropic, ["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing): the rates of Section 8.
- LangChain, ["Multi-agent"](https://docs.langchain.com/oss/python/langchain/multi-agent) documentation (consulted 23 December 2026): library patterns.
- Wu, Q. *et al.*, ["AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation"](https://arxiv.org/abs/2308.08155) (2023).
- OpenAI, ["Swarm"](https://github.com/openai/swarm) (GitHub repository, 2024): an experimental, educational library of hand-offs, since replaced by the OpenAI Agents SDK.

---

## What to read next

- **[Post 14 - The system prompt as software](ctx-014):** opens Part III with layer 01, where a sub-agent's contract is written.
- **[Post 26 - The modern agentic workflow](ctx-026):** sub-agents and the orchestrator pattern as coding hosts ship them.
