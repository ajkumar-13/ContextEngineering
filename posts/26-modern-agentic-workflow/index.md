# 26 - The modern agentic workflow

> **TL;DR.** A coding agent can work carefully, pass every test and still break something, because what it needed to know stood nowhere in the repository, or only in a sentence. We look at the loop that Claude Code, Codex, Cursor and Aider share, and at the files that steer it: standing rules, skills, sub-agents and hooks. Which of them can the model ignore, and which not? And what does a long session still cost, now that the cache makes re-reading cheap?

![Repository files feed the six-layer window: rules and skill descriptions into layer 01, MCP servers into layer 02, sub-agent summaries and hook messages into layer 05.](diagrams/00-hero-modern-agentic-workflow.svg)

*The files in a repository decide what the agent reads. MCP is the Model Context Protocol, for other people's tools.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **These tools share one loop.** The host loads the context, the model picks the next step, tools run, and the window grows until somebody shortens it.
- **A rules file informs, and a hook enforces.** The model follows a sentence most of the time. A hook in front of a tool call stops it by exiting with code 2, every time.
- **A hook guards one door.** Ours checks the editing tools. A shell command that writes to the same file goes around it.
- **Skills load when they are needed.** In Claude Code the description decides when. Codex's command-line tool shows the model only the names.
- **Delegate what has a clean contract.** The parent sees a summary, and a summary can hide a skipped test.
- **Long sessions read a lot, and caching hides it.** In our example, compaction cuts the input by almost two thirds, and the cached bill from 6.24 to 4.06 dollars.

**Have ten minutes?** Read [Section 3](#3-agentsmd-and-claudemd) for the rules file, [Section 6](#6-hooks) for the guard and its gaps, and [the case file](#case-file-the-dairy-one-month-later) for three repairs that sound right.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 13 - Isolate strategies](ctx-013), [Post 14 - The system prompt as software](ctx-014).
>
> **Safe to skip?** Yes, if your repository has reviewed rules, skills and hooks, your sub-agents have turn caps, and you know what your guards do not cover.
>
> **After reading, you will be able to:**
>
> - Describe the agent loop that coding hosts share, and say which decisions the host makes and which the model makes.
> - Write a project's AGENTS.md in the five-block form, and explain how it, CLAUDE.md and a skill's SKILL.md reach the window.
> - Configure a hook that blocks or reports an edit, and say which hook events can stop the action.
> - Delegate a scoped task to a sub-agent with a contract and a turn cap, and say which work stays in the main agent.
> - Recognise the four workflow anti-patterns, and work out what an uncompacted session costs against a compacted one.

---

## 1. The question: what did the coding tools converge on?

A small cheese dairy, which we invented, runs its cellars with its own software, kept by two people and a coding agent. One morning the dashboard shows 920 percent humidity in cellar 2, and the agent is asked to fix it. It finds that the sensor's driver, in `vendor/`, reports tenths of a percent. It divides by ten there, adds a test and runs the whole suite. Everything passes, and the dashboard says 92.

By the next morning the wheels are swimming. A small computer in the cellar loads the same driver to control the humidifier, and it had always known about the tenths. It took 92 for 9.2 percent, and humidified all night.

Nothing in the repository mentioned that computer. `AGENTS.md` did say "Avoid changes in `vendor/` where possible". Here it had not seemed possible.

The first editor assistants, autocomplete plus a chat panel, could not have done this. Today's **hosts**, the programs around the model, let an agent read and edit the whole project and run commands. "This is different from inline code assistants that only see the current file", says ["How Claude Code works"](https://code.claude.com/docs/en/how-claude-code-works). Your job moves from prompting line by line to briefing task by task.

So context engineering moves into the repository. Its files decide what the model reads on every call, and they are reviewed like code ([post 14](ctx-014)). Most examples follow Claude Code, as documented on 24 December 2026.

---

## 2. The agent loop

Coding hosts share one simple loop. Claude Code, Codex and Cursor run it by themselves. Aider keeps you closer: you usually add the files to the chat.

```text
load context: the rules file, the list of skills, the tools
while the task is not done:
    model call: read the window, decide the next step
    tool calls: read, search, edit, run
    append calls and results to the window
    compact the window when it nears its limit
hand back: a summary of what changed, for review
```

The model reasons and picks the tools, and "Claude Code is the layer around the model that provides the tools and manages the context the model sees."

> **Predict first.** The dairy's `AGENTS.md` has grown to 3,000 tokens. The host loads it once, for a session of 120 model calls. How many input tokens does the file account for?
>
> - **A.** 3,000, because it is loaded once
> - **B.** 360,000
> - **C.** 3,000 for each compaction, because the host then loads it again

<details>
<summary>Check your prediction</summary>

**B.** The host reads the file from disk once, but the model keeps nothing between calls, so each of the 120 requests carries it: $120 \times 3{,}000 = 360{,}000$. On Claude Opus 5.6, that is 1.44 dollars without caching, and about 9 cents with it. The larger price may be attention: every line competes with the task.

</details>

Every model call reads the whole window again, so cost and speed depend on its size and on the number of calls. Four decisions about it are the host's, each an operation of [post 07](ctx-007):

1. **The standing instructions.** `AGENTS.md` or `CLAUDE.md` is selected into layer 01, the system prompt, every session.
2. **The tool catalogue.** File, search and shell tools and those of MCP servers ([post 15](ctx-015)) fill layer 02. In Claude Code, "MCP tool definitions are deferred by default and loaded on demand via tool search": a select again.
3. **Compression.** Near a limit, Claude Code "compacts the conversation into a summary", which replaces most of layer 05, conversation history. `/compact` does it on request ([post 12](ctx-012), Section 8).
4. **Delegation.** Sub-agents get windows of their own: isolate.

The model's own choices are mostly selects. It searches the repository and reads the few files that the next step needs, so the choice between long context and retrieval ([post 25](ctx-025)) comes up on every turn.

> **Watch out.** A session that runs all day gets worse by the afternoon. What you typed in the morning is buried, and after a compaction "detailed instructions from early in the conversation may be lost". Put a rule that must last into the rules file, which the host reads again.

---

## 3. `AGENTS.md` and `CLAUDE.md`

All hosts keep the standing instructions in a file beside the code. Then they differ:

| Host | Rules file | Nested files |
|---|---|---|
| Claude Code | `CLAUDE.md`, or else `AGENTS.md` | joined, from the top down; a subdirectory's file loads once work reaches it |
| Codex | `AGENTS.md` | joined from the project root to the directory where Codex started; the later file overrides |
| Cursor (its documentation now says "Grok Build") | `AGENTS.md`, or its own rule files | joined, "with more specific instructions taking precedence" |
| Aider | the file you name with `aider --read`, "marked as read-only" | none described |

By default, Claude Code reads `AGENTS.md` only if no `CLAUDE.md` or `CLAUDE.local.md` stands in the working directory or above it.

Sources: Claude Code's ["How Claude remembers your project"](https://code.claude.com/docs/en/memory), Codex's ["Custom instructions with AGENTS.md"](https://learn.chatgpt.com/docs/agent-configuration/agents-md), Cursor's ["Rules"](https://docs.grok.com/build/agents-window/rules) and Aider's ["Specifying coding conventions"](https://aider.chat/docs/usage/conventions.html). The format's own site, [agents.md](https://agents.md/), says: "The closest AGENTS.md to the edited file wins".

Claude Code delivers the file as a user message after the system prompt, and it still does the job of layer 01. To serve every host with one file, write `AGENTS.md`, and import it into a short `CLAUDE.md` with the line `@AGENTS.md`.

A nested `CLAUDE.md` takes no rule away from the root's ([post 14](ctx-014), Section 4).

After the wet night, the dairy has a new rule, with the issue that motivated it:

```markdown
- Convert sensor units in `app/climate.py`. Never edit `vendor/` or
  `legacy/`: the cellar computer loads them too. A hook enforces this. [#142]
```

The old sentence only asked for restraint. This one says where the change belongs, and why. The file has the five blocks of [post 14](ctx-014): identity, rules, format, knowledge and tool-use guidance.

<details>
<summary>Show the whole AGENTS.md, in five blocks</summary>

```markdown
# AGENTS.md for the cellar repository

## Identity
A Python 3.12 and FastAPI service for a cheese dairy: cellar climate,
ripening schedules and labels, on PostgreSQL 16.
Agents implement changes and open pull requests here; they do not deploy.

## Rules
- Every change in behaviour ships with a test in `tests/`. [#117]
- Convert sensor units in `app/climate.py`. Never edit `vendor/` or
  `legacy/`: the cellar computer loads them too. A hook enforces this. [#142]
- Open a pull request for every change; never commit to `main`. [#150]

## Format
- Pull-request titles use Conventional Commits (feat, fix, chore, refactor).

## Knowledge
- Build: `make build`. Test: `make test` (starts PostgreSQL in Docker).

## Tool-use guidance
- `make migrate`: generate and apply Alembic migrations.
- `/run-tests` (a project skill): runs `make test`, lists the failures.
```

</details>

**Iterate from minimal**: add a rule when a real failure motivates it, such as a commit that continuous integration (CI) rejected. Claude Code's documentation sets a target of under 200 lines per `CLAUDE.md`.

---

## 4. Skills

A checklist for database migrations is needed once a month and would cost tokens on every call. As a **skill**, it loads only when a task calls for it.

The format comes from Anthropic (["Equipping agents for the real world with Agent Skills"](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills), October 2025), and has been an open standard since December 2025. By its [specification](https://agentskills.io/specification), a skill is a directory with any scripts it uses and a `SKILL.md`, whose front matter gives a `name` and a `description`.

<details>
<summary>Show a minimal project skill, .claude/skills/write-migration/SKILL.md</summary>

```markdown
---
name: write-migration
description: Draft an Alembic migration for a schema change to the cellar database. Use when a task adds, drops or alters a table or a column.
---

## Steps
1. Read the current model in `app/models/`.
2. Generate the migration with `make migrate`.
3. Check that the generated file touches only the intended tables.

## Example
Before: add a `washed_at` column to `wheels`.
After: a migration that adds the nullable column and a matching index.
```

</details>

**How does the agent know when?** In Claude Code, by the description. ["Extend Claude with skills"](https://code.claude.com/docs/en/skills) says that "skill descriptions are loaded into context so Claude knows what's available, but full skill content only loads when invoked". No list of keywords fires a skill: the model compares the task with the description, and with an optional `when_to_use` field appended to it.

Codex's command-line tool has shown only names and locations at first since version 0.176.0 (["Build skills"](https://learn.chatgpt.com/docs/build-skills)). A skill for both hosts needs a telling name as well, and a second home: Codex and Cursor read `.agents/skills/`.

> **Watch out.** A skill called `db-help`, described as "Database helper", may never load. Nothing in it says "migration", so the agent writes one without the team's checks. Say what the skill does and when to use it.

**Which copy wins?** If a project's skill in `.claude/skills/<skill-name>/SKILL.md` and your own in `~/.claude/skills/` share a name, Claude Code's order is "Enterprise over personal, and personal over project". For sub-agents, the project beats yours.

Two habits pay off: **one concern per skill**, and **examples over instructions**. What the agent learns about one user belongs in memory instead ([post 16](ctx-016), Section 6).

---

## 5. Sub-agents and the orchestrator pattern

The main agent can hand a scoped task to a **sub-agent**. In Claude Code, it "runs in its own context window with a custom system prompt" and specific tools, under your permission rules, and "returns only the summary" (["Create custom subagents"](https://code.claude.com/docs/en/sub-agents)).

A **research** sub-agent, such as the built-in Explore, reports how a module is wired. A **test-and-fix** sub-agent keeps the test logs in its own window. You define your own as Markdown files in `.claude/agents/`, with a `name`, a `description`, and optional fields such as `tools` and `maxTurns`.

Delegation takes four steps. The parent (1) frames a scoped task and names the result it expects. It (2) spawns the sub-agent with a fresh window, only the tools the task needs and a turn cap. Then the sub-agent (3) runs its own loop of reads, tool calls and retries in isolation. Last, the parent (4) folds only the returned summary into its window.

![Two lanes, the parent's window and the sub-agent's, across four steps: frame, spawn, the sub-agent's own loop, which never reaches the parent, and fold in the summary.](diagrams/02-orchestrator-handshake.svg)

*The summary keeps the parent's window small. It also hides the child's mistakes.*

**Cap the turns.** A stuck child burns tokens. In Claude Code, `maxTurns` limits the "number of agentic turns before the subagent stops", and what comes back is marked as partial. A sub-agent can also start its own, by default "up to three layers below the main conversation".

> **Predict first.** After the wet night, the main agent asks a sub-agent with a cap of ten turns: "Which programs load the sensor driver?" The answer names two files, and it is marked as partial. What does the main agent know?
>
> - **A.** Two programs load the driver.
> - **B.** Nothing yet, because a partial answer has to be thrown away.
> - **C.** At least two programs load it, if the report is right.

<details>
<summary>Check your prediction</summary>

**C.** The cap ended the search, and the search had not ended by itself. Two findings are worth having, and they can be checked by opening two files. What is missing is the end of the list, and here one missing program means a wet cellar. The parent can let the child continue, or split the search by folder.

</details>

**Make the contract explicit.** The sub-agent returns what it found, what it changed, which tests ran and which passed. The parent checks it before acting ([post 13](ctx-013), Section 5).

> **Watch out.** "All tests pass" can be true of the tests that ran. Your child ran a subset, and CI fails on the rest. A summary can hide a skipped test, a hard-coded value or an edit that nobody asked for. Read whole transcripts on a sample.

A child may not know your rules either: Explore starts without the rules file. Repeat in the brief any rule that matters.

**The case against all this.** In ["Don't Build Multi-Agents"](https://cognition.com/blog/dont-build-multi-agents) (June 2025), Walden Yan of Cognition argues that agents working in parallel make implicit decisions that conflict, and recommends one single-threaded, linear agent.

Cognition's follow-up of April 2026, ["Multi-Agents: What's Actually Working"](https://cognition.com/blog/multi-agents-working), lets several agents contribute "while writes stay single-threaded". We agree ([post 13](ctx-013), Section 9). Delegate a task with a fully specified input and a finite, structured output, which needs none of the parent's evolving state. Whatever must stay coherent stays in the main agent.

---

## 6. Hooks

"Never edit `vendor/`" is still a sentence. A **hook** is a command that the host runs at a fixed point of the loop. The model sees only what the hook chooses to say.

In Claude Code (["Hooks reference"](https://code.claude.com/docs/en/hooks)), you register a hook in a settings file such as `.claude/settings.json`, by event and by a matcher on the tool's name. The host passes it the event as JavaScript Object Notation (JSON) on standard input, and the exit code is the answer:

- **Exit 0** raises no objection.
- **"Exit with code 2 to block the action."** The hook's standard error becomes the message. Before a tool call, it blocks the call and tells the model why. After a tool call, it can only tell, because the tool has already run.
- **Any other code** is by default a "non-blocking error": the action goes ahead.

> **Watch out.** A guard that exits with code 1 blocks nothing, and that is also the code of a Python script that crashes. A policy hook must exit 2. Give it `"onFailure": "block"` in the settings too (version 2.1.295 or later), and a crash or a wrong path stops the edit as well.

[`edit_hooks.py`](codebox) holds two hooks for the matcher `Edit|Write`. The guard runs under `PreToolUse`:

```python
def guard(event):
    """PreToolUse on Edit|Write: block an edit outside the project or inside a protected directory."""
    root = Path(os.environ["CLAUDE_PROJECT_DIR"]).resolve()   # not event["cwd"], which follows every cd
    target = (root / event["tool_input"]["file_path"]).resolve()
    if not target.is_relative_to(root):
        return 2, "blocked: the file is outside the project."
    parts = target.relative_to(root).parts
    top = parts[0].casefold() if parts else ""   # Vendor/ and vendor/ can be the same directory
    if top in PROTECTED:
        return 2, f"blocked: {top}/ is read-only here; change the code that calls it."
    return 0, ""
```

<details>
<summary>Show how the guard is registered</summary>

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "python",
            "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/edit_hooks.py", "guard"],
            "onFailure": "block"
          }
        ]
      }
    ]
  }
}
```

</details>

The second hook, `compile_check`, runs after each edit, under `PostToolUse`. It reports a Python file that no longer parses, so that the model can repair it with its next call.

<details>
<summary>Show the script's output</summary>

The script builds a throwaway project and calls its hooks six times, as the host would:

```text
PreToolUse   Edit   app/climate.py      exit 0  allowed
PreToolUse   Edit   vendor/sensor.py    exit 2  blocked: vendor/ is read-only here; change the code that calls it.
PreToolUse   Edit   the same, after cd  exit 2  blocked: vendor/ is read-only here; change the code that calls it.
PreToolUse   Write  ../.env             exit 2  blocked: the file is outside the project.
PostToolUse  Edit   app/climate.py      exit 0  passed
PostToolUse  Edit   app/labels.py       exit 2  labels.py line 1: expected ':'.
```

In the third line, the agent has first changed into `vendor/`. The event's `cwd` field follows it there. A guard that took `cwd` for the project's root would have found nothing wrong.

</details>

> **Find the mistake.** A keeper of the dairy tests the guard: "I asked the agent to edit `vendor/sensor.py`, and it was blocked. Nothing in `vendor/` can change any more."

<details>
<summary>Show the mistake</summary>

**The test tried one door.** The matcher names two tools, `Edit` and `Write`. A shell command such as `sed -i`, or a script that opens the file itself, never reaches this guard. The test shows that the guard works where it stands.

</details>

Nor does the guard see `NotebookEdit`, MCP tools that write files, a hard link to a protected file, or a `vendor/` deeper in the tree, such as the copy in a worktree. It does not protect its own script either. A symbolic link into `vendor/` is covered, because `resolve()` follows it, but not a `vendor/` that is itself a link.

> **Tip.** Claude Code's own [permission rules](https://code.claude.com/docs/en/permissions) cover more doors. A deny rule `Edit(/vendor/**)` in the project's settings holds for all built-in editing tools, and for shell commands that Claude Code recognises, such as `sed`. A program that opens files by itself still gets past.

Other hooks stand at other points of the loop:

![The agent loop from session start to session end with six hook events: PreToolUse, UserPromptSubmit and PreCompact can block; PostToolUse, SessionStart and SessionEnd cannot.](diagrams/01-hook-points.svg)

*Only a hook in front of an action can stop it.*

- **`PostToolUse`** runs the formatter or the relevant test, or records a trace span ([post 22](ctx-022)).
- **`SessionStart`** adds its plain-text output "to Claude's context": a select.
- **`PreCompact` and `SessionEnd`** suit housekeeping, such as archiving the transcript. `SessionEnd` has 1.5 seconds by default.

Local security controls belong in `PreToolUse` (D1 of [post 23](ctx-023), Section 5): a delete outside the project, a force push.

> **Watch out.** Read a hook before you trust it. "Command hooks execute shell commands with your full user permissions", warns the reference. Interactively, Claude Code holds a cloned repository's hooks back until you trust the folder. A scripted run with `claude -p` never asks, and runs them.

---

## 7. The four workflow anti-patterns

### Anti-pattern 1: letting the history grow without compaction

[`session_cost.py`](codebox) replays one session with illustrative sizes. Layers 01 and 02 take 18,000 tokens. Each of 120 model calls adds a tool call of 300 tokens and a result of 2,200 to layer 05.

> **Predict first.** Nothing is ever removed. Which share of the session's input tokens do the first 60 calls read?
>
> - **A.** A little over a quarter
> - **B.** Half
> - **C.** About three quarters, because agents explore most at the start

<details>
<summary>Check your prediction</summary>

**A.** Each call reads all earlier ones again. The first 60 read $60 \times 18{,}000 + 2{,}500 \times (0 + 1 + \dots + 59) = 5{,}505{,}000$ tokens, and all 120 read 20,010,000. That is 27.5 percent. Exploring early adds no more here, because in this example every step has the same size. The second half of a session is the expensive one.

</details>

The last call alone reads $18{,}000 + 119 \times 2{,}500 = 315{,}500$ tokens. The input grows with the square of the session's length. Now compare a policy that compacts whenever the window would pass 100,000 tokens, into a summary of 5,000:

| On Claude Opus 5.6 | Input tokens | Largest window | Without caching | With caching |
|---|---|---|---|---|
| No compaction | 20,010,000 | 315,500 | 80.76 dollars | 6.24 dollars |
| Compact at 100,000 | 7,254,000 | 95,500 | 30.04 dollars | 4.06 dollars |

![The window over 120 model calls: without compaction a straight climb from 18,000 to 315,500 tokens; with compaction a sawtooth up to 95,500 and back to 23,000, three times.](diagrams/03-session-window.svg)

*The area under each line is the session's input, apart from the three calls that write a summary.*

Prices are as in [post 05](ctx-005): 4 dollars per million input tokens and 20 per million output, a cache write at 1.25 times the input price, a read at 0.05 times. We assume that no pause outlasts the cache, and leave out thinking.

Without caching, the long session costs 2.7 times as much, and with it 1.5 times. While the cache holds, the bill is no longer the main reason to compact. After a pause that outlasts it, the last window alone costs 1.58 dollars to write again. **Caching makes the long window cheap, and the model still has to read it.** Distraction and lost-in-the-middle set in ([post 06](ctx-006), Sections 2 and 5).

So compact at a natural break, with `/compact` and a focus, and start afresh with `/clear` when the task changes. The automatic pass comes late. With a million-token window, its default is about 367,000 tokens ([model configuration](https://code.claude.com/docs/en/model-config)), and our session never gets there.

### Anti-pattern 2: over-broad task framing

"Refactor the codebase" is a research project and not a task, and the agent spends its budget exploring. Give it a scope and a definition of done: as a rule of thumb, what a person would finish in one sitting.

### Anti-pattern 3: letting the agent edit and run everything unasked

Claude Code's checkpoints undo edits made with its file tools. A file that only a shell command changed "isn't tracked and stays as it is" ([checkpointing](https://code.claude.com/docs/en/checkpointing)), and "Actions that affect remote systems (databases, APIs, deployments) can't be checkpointed." So deleting files, force-pushing, dropping tables and deploying need a permission rule or a hook, and your confirmation ([post 15](ctx-015), Section 6). In auto mode, a model reviews most actions in your place. That is a filter, and not your approval.

### Anti-pattern 4: no skills, no hooks, a default `AGENTS.md`

Every session starts cold, and the same mistakes come back. The cure is Sections 3 to 6.

---

## 8. The session as a unit of work

**Treat a session like work with a colleague:** brief the agent, check in at the boundaries, and review the diff. Here the dairy's agent adds a `washed_at` column to `wheels`. W, S, C and I stand for write, select, compress and isolate, 01 for the system prompt and 05 for the conversation history:

| # | Event | Op | Layer |
|---|---|---|---|
| 1 | A reviewed rule is added to `AGENTS.md`. | W | 01 |
| 2 | The host loads `AGENTS.md` and the skills' descriptions. | S | 01 |
| 3 | A `SessionStart` hook prints the branch's open issue. | S | 05 |
| 4 | The task matches `write-migration`, and its `SKILL.md` loads. | S | 01 |
| 5 | A research sub-agent reads the ripening module and returns a summary. | I | 05 |
| 6 | The agent writes its plan to a notes file. | W | none |
| 7 | At a break, `/compact` replaces the history with a summary. | C | 05 |
| 8 | The agent reads its notes file back. | S | 05 |
| 9 | A `SessionEnd` hook archives the transcript. | W | none |

The rules file and the skill are placed by their job, although Claude Code delivers both as messages.

---

## Case file: the dairy, one month later

The keepers, Ada and Jon, use Claude Code with its default settings, and ask you to review their setup. The repository has the `AGENTS.md` of Section 3, no `CLAUDE.md`, and the guard of Section 6.

Since Tuesday, Jon's agent commits to `main` and converts units wherever it likes, from the first task of a fresh session. Ada's follows the rules, on the same commit. Jon has added one thing, a private `CLAUDE.local.md` at the root, with the line "Answer in Danish."

> **Case question 1.** What is wrong?
>
> - **A.** The rules have slipped into the middle of a long history, where the model overlooks them.
> - **B.** The private file is read last, so it outranks the team's rules.
> - **C.** Jon's agent no longer reads `AGENTS.md`.

<details>
<summary>Check your answer</summary>

**C.** By default, Claude Code reads `AGENTS.md` only if there is no `CLAUDE.md` or `CLAUDE.local.md` in the working directory or above it. Jon's one line counts, and the whole rules file is gone, without an error. A does not fit a fresh session. B would matter if two rules disagreed, and a language has no quarrel with `main`. Ada cannot see the cause, because the file is not in the repository. A `CLAUDE.md` with the line `@AGENTS.md` repairs it for both.

</details>

Next, a pull request. Asked to format the code, an agent ran the formatter in the shell, over the whole project. `vendor/sensor.py` is among the changed files, and the guard said nothing.

> **Case question 2.** Which repair do you ask for?
>
> - **A.** A check on the pull request that fails when a file in `vendor/` differs
> - **B.** The shell tool added to the guard's matcher
> - **C.** The guard moved to `PostToolUse`, so that it sees what has changed

<details>
<summary>Check your answer</summary>

**A.** It looks at the result, whichever tool produced it, and a person can approve a real update of the driver. With B, look at the code: the guard reads `file_path`, and a shell call has a `command` instead. The script crashes, and with `onFailure` set to `block` it stops every shell command, the tests included. With C, the same two tools are watched, only later. The deny rule of Section 6 would not have helped either, because a formatter opens the files itself. Keep the guard. It tells the model early where to go instead.

</details>

Last, the bill. The dairy also runs a night agent, a loop that Ada wrote, with the sizes and prices of Section 7. Compacting at 100,000 tokens saved a third, so Jon proposes 30,000.

> **Case question 3.** What happens to the cached bill of 4.06 dollars?
>
> - **A.** It falls again, because each call reads less.
> - **B.** It rises above the 6.24 dollars of never compacting.
> - **C.** It hardly moves, because cached tokens cost next to nothing.

<details>
<summary>Check your answer</summary>

**B.** After a compaction, the window holds 18,000 tokens and a summary of 5,000. Two calls later it is back at the limit. So the session compacts 58 times, and the summaries alone cost $58 \times 5{,}000 \times 20 / 10^6 = 5.80$ dollars of output. The input does shrink, and with caching it was the cheap part. This is the whole output of the script:

```text
illustrative session: 120 calls, prefix 18000 tokens, +2500 tokens per call
prices: Claude Opus 5.6, 4 and 20 dollars per million, cache write 1.25x, cache read 0.05x
                        input tokens  peak window  compactions  uncached $  cached $
no compaction               20010000       315500            0       80.76      6.24
compact at 100000            7254000        95500            3       30.04      4.06
compact at 30000             4524000        25500           58       24.62     10.33
against compacting at 100000, no compaction reads 2.8 times the input and costs 1.5 times as much with caching
```

</details>

<details>
<summary>Close the case</summary>

Commit a `CLAUDE.md` that imports `AGENTS.md`, let the pull request fail on any change in `vendor/`, and leave the limit at 100,000. Then finish the first job. The keepers know why nobody may touch the driver, and the rule now says so. But the cellar computer's own code still stands in no repository. The next careful agent, or the next careful person, deserves to find it.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Working without an `AGENTS.md`, or with a bloated one that contradicts itself.
2. Writing a rule where only a hook will do, and trusting a hook at doors it does not watch.
3. Letting a session run on, or compacting so often that the summaries eat the saving.
4. Starting sub-agents without a turn cap or a contract, and believing their summaries.
5. Treating the agent as a faster autocomplete, instead of delegating scoped tasks and reviewing them.

---

## Further reading

- Anthropic, ["How Claude Code works"](https://code.claude.com/docs/en/how-claude-code-works) and ["Hooks reference"](https://code.claude.com/docs/en/hooks): the two pages to start with.
- The two open formats: [AGENTS.md](https://agents.md/) and the Agent Skills [specification](https://agentskills.io/specification).
- Cognition (Walden Yan), ["Don't Build Multi-Agents"](https://cognition.com/blog/dont-build-multi-agents) (June 2025) and ["Multi-Agents: What's Actually Working"](https://cognition.com/blog/multi-agents-working) (April 2026).
- Anthropic, ["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing): the rates of Section 7.

---

## What to read next

- **[Post 27 - Remote agentic workflow](ctx-027):** the same workflow on a remote machine.
- **[Post 28 - Build #1: RAG chatbot from scratch](ctx-028):** the first build, in one repository.
