# 14 - The system prompt as software

> **TL;DR.** The system prompt holds the standing instructions of an application built on a large language model (LLM). Many hands edit it, and each edit looks harmless, because it is only a sentence. In this post we treat the prompt as code: we sort it into blocks, write rules that a model can follow, and put a gate in front of every change. Then we send a well-meant sentence through it, and ask what a green light is worth.

![The six-layer stack on the left with layer 01, the system prompt, opened out into five blocks in order: identity, rules, format, knowledge and tool-use guidance, each with its job and one line of the snippet's prompt; the tool schemas sit in layer 02.](diagrams/01-five-blocks.svg)

*The system prompt is layer 01 of the six layers in [post 02](ctx-002). Tool descriptions, including those that arrive through the Model Context Protocol (MCP), live in layer 02.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Give every line a place.** Five blocks cover a system prompt: identity, rules, format, knowledge and tool-use guidance.
- **Write rules that can be followed and checked.** One concept each, born of a real failure, positive, specific, with an example for a complex format, and reviewed like code.
- **Know how your host loads files.** With `AGENTS.md`, the closest file wins. Claude Code joins its `CLAUDE.md` files, so a nested one adds to the root and replaces nothing.
- **An edit is cheap, and a line is not.** On our example agent, one rule edit costs a few cents at most in extra caching. Fifty more tokens cost a dollar a day.
- **A gate catches only what it looks at.** In our toy example, a new refund rule is blocked by a static check and by two of ten test cases. The same policy in other words would pass both.
- **So watch production too,** with each chart split by prompt version.

**Have ten minutes?** Read [Section 3](#3-the-six-rules) for the rules, [Section 6](#6-testing-the-harness-without-which-prompts-rot) for the gate, and [the case file](#case-file-saturday-cake) for a sentence that slips through one.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 02 - The six layers of context](ctx-002).
>
> **Safe to skip?** You can skip this post if every system prompt that you run is already split into named blocks, versioned, reviewed in pull requests, and guarded by a regression suite on every change.
>
> **After reading, you will be able to:**
>
> - Decompose a system prompt into the five named blocks (identity, rules, format, knowledge, tool-use guidance) and place a given line in one of them.
> - Apply the six rules for writing rules to rewrite a weak or speculative rule into one a model can follow and a reviewer can audit.
> - Explain how AGENTS.md, CLAUDE.md and SKILL.md files reach the window, and how nested files are resolved.
> - Lay out a prompt so its stable prefix caches, and say which edits invalidate the cached prefix and what that costs.
> - Wire the minimum CI harness for a prompt: a regression set, a scoring rule and a gate that blocks a contradictory rule.
> - Choose the production signals that show a prompt change has gone wrong after it passed the gate.

---

## 1. The question: what does it mean to treat the system prompt as software?

A bakery chain has an assistant for its shops. It answers questions about allergens, orders and refunds from a system prompt of 140 lines. Line 61 says: "Do not recommend the rye loaf."

Nobody knows why. The rye loaf is on sale in every shop. Somebody wants to delete the line. Somebody else remembers something about an allergen, two managers ago. So the line stays, and the model reads it on every call.

Many system prompts grow like this, a sentence for each incident, without review or tests. Months later nobody can say which sentence still carries a load.

The remedy is to treat the prompt as **code**: versioned in git, reviewed in pull requests, tested in **continuous integration** (CI, automated checks on every change), and monitored in production.

---

## 2. The five blocks

[Post 02](ctx-002) lists five blocks that a system prompt typically covers. They are a teaching structure and not an industry standard: they give every line a place, and show you what is missing.

Our script, [`prompt_ci.py`](codebox), assembles an invented support agent's system prompt from five versioned parts:

```text
## Identity
You are the support agent for Acme. You help customers with billing, account and
shipping questions, and hand anything else to a human.

## Rules
- [#412] Refunds above 1000 dollars go to a manager for approval.
- [#377] Quote a delivery date only when it is in the order record.
- [#455] Reply in formal British English.

## Format
Answer in plain prose of at most 150 words. Cite the order id in brackets,
as [A-1234], whenever the reply concerns an order.

## Knowledge
Office hours are 9:00 to 18:00 IST, Monday to Saturday; the office is closed on Sunday.

## Tool-use guidance
- lookup_order: questions about where an order is.
- refund_order: refunds the rules let a support agent approve.
- escalate_to_manager: refunds the rules send to a manager.
- handoff_to_human: anything outside billing, account and shipping.
```

**Identity** is one short paragraph: who the agent is, whom it serves, where its scope ends. Anthropic's ["Prompting best practices"](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) says: "Setting a role in the system prompt focuses Claude's behavior and tone for your use case."

**Rules** are hard constraints: what the agent must or must not do. Each carries the id of the incident behind it, such as `[#412]`, so you can tell a live constraint from a fossil. The rye loaf has none.

**Format** is the shape of every reply: length, structure, citation style.

> **Watch out.** Other programs may depend on the format block. Change `[A-1234]` to `(A-1234)`, and a parser that looks for square brackets silently stops finding order ids. What looks like a tweak of the wording is a breaking change.

**Knowledge** holds small, stable facts needed on almost every call: office hours, the fiscal year, the product's name. Anything large or rarely needed, such as a list of frequent questions, is fetched into layer 04, retrieved chunks, for the turn that needs it.

**Tool-use guidance** says when to reach for which tool, one line per tool. It adds the judgement that the schemas in layer 02 cannot carry ([post 15](ctx-015)).

A prompt may lack a block, but its authors should be able to say which one, and why.

### When a line fits two blocks

"Cite the order id in brackets" is a rule, because the agent must cite, and a format, because of the brackets. The blocks are a checklist and not a filing system. A workable test:

- What constrains the agent's actions is a rule.
- What constrains the look of the reply is format.
- What states a fact is knowledge.

A line that is truly both goes where a reader will look first, and only there.

> **Watch out.** Do not state one fact in two blocks "to be safe". If the refund limit stands in the rules and in the tool-use guidance, a later edit changes one copy, and the model reads two limits.

---

## 3. The six rules

A rule in the right place can still be a bad rule.

> **Predict first.** Each call to the bakery's assistant carries its standing rules, today's recipe sheet, and the question. Which of these rules can the model not follow, however carefully it reads?
>
> - **A.** "Name every allergen that the sheet lists for the product."
> - **B.** "Answer in the language of the question."
> - **C.** "Say so if an allergen was added since last week."

<details>
<summary>Check your prediction</summary>

**C.** Its wording is fine. But the request holds only today's sheet, and the model keeps nothing from last week's calls ([post 02](ctx-002)). It may say nothing, or make up a change. No rewording repairs that. Put the date of the last change beside each allergen on the sheet, and the rule works. Before you polish a rule, ask what it needs, and whether the request carries it.

</details>

Once the information is there, the wording matters. Unclear rules cause what [post 06](ctx-006) (Section 3) calls confusion, the failure mode of layers 01 and 02. These six rules are the first fix:

1. **One concept per rule.** "Never refund over 1,000 dollars without manager approval and always cite sources" is two rules. A model that follows one half has partly complied, and nobody can see it.
2. **Motivated by failure, not by speculation.** Add a rule when a real interaction went wrong, and not because a future one might. Speculative rules pile up and start to contradict each other. The issue id records the failure. Say why the rule matters, too: that can help the model understand your goals, says Anthropic's page.
3. **Positive over negative.** "Reply in formal English" names a target. "Do not be casual" leaves a wide space of acceptable replies. Anthropic's page agrees: "Tell Claude what to do instead of what not to do". So `[#377]` says when to quote a delivery date, and not "never speculate about delivery dates".
4. **Specific over vague.** "At most 150 words" beats "be concise". Both nudge the model, but a reviewer or a test can check only the first.
5. **Examples beat instructions for complex format.** One good example, and perhaps a bad one, often replaces a paragraph of rules. Anthropic's page calls examples "one of the most reliable ways to steer Claude's output format, tone, and structure."
6. **Reviewed like code.** Every change is a diff, with a reviewer and a commit message that justifies it in one sentence.

Four of the six replace one wording with another. The second and the sixth are habits of process, and would have saved the bakery its argument about rye.

> **Tip.** Have you found a line that nobody can explain? Do not delete it in passing. Write a test case for what it might protect. Then remove it in a change of its own, so that you can take exactly that change back.

---

## 4. Versioning, `AGENTS.md`, `CLAUDE.md` and `SKILL.md`

The system prompt belongs in version control, in one of two layouts:

- **One file**, such as `prompts/system.md`, read at start-up.
- **Composed from blocks**, each a file with its own version, joined in a fixed order. This suits a team in which support policy owns the rules, and product owns the identity.

Our script works the second way:

```text
prompt v1 (identity 1.0.0, rules 1.2.0, format 1.1.0, knowledge 1.0.0, tool-use guidance 1.0.0)
```

For an agent that works on a repository, the same idea comes as files checked in beside the code. [Post 08](ctx-008), Section 4, treats them as a place to write to. How do they reach the window?

**`AGENTS.md`** gives standing instructions for the session, in an open format that Codex, Cursor, Gemini CLI and others support. The [agents.md](https://agents.md/) site has a rule for nested files: "The closest AGENTS.md to the edited file wins; explicit user chat prompts override everything."

**`CLAUDE.md`** belongs to Claude Code, which works differently, according to ["How Claude remembers your project"](https://code.claude.com/docs/en/memory):

- At launch it joins the `CLAUDE.md` files from the highest folder down to the working directory, so the closest is read last. A subdirectory's file is added once Claude reads, writes or edits another file there.
- The content "is delivered as a user message after the system prompt, not as part of the system prompt itself." It still does the job of layer 01.
- By default, `AGENTS.md` is read only if there is no `CLAUDE.md` or `CLAUDE.local.md` in the working directory or above it. A `CLAUDE.md` can import it with the line `@AGENTS.md`, so that one shared file serves every tool.

> **Predict first.** The bakery's repository has one `CLAUDE.md`, at the root: "Print weights in ounces." The label team adds `labels/AGENTS.md`: "Print weights in grams." Claude Code starts at the root, with default settings, and edits `labels/print.py`. Which rule does it read?
>
> - **A.** Grams, because the closest file wins
> - **B.** Ounces
> - **C.** Both, because nested files are joined

<details>
<summary>Check your prediction</summary>

**B.** There is a `CLAUDE.md` in the working directory, so by default Claude Code does not read `AGENTS.md` files at all. A is the rule on the format's own site, for agents that follow it. C would be right if the nested file were a `CLAUDE.md`. So two developers with different tools can get different labels from one repository.

</details>

> **Watch out.** A nested `CLAUDE.md` does not switch off the root's rule. Write "grams" in `labels/CLAUDE.md`, and Claude reads both units. If two instructions disagree, says the same page, it "may pick one arbitrarily". Say in the root file where ounces apply.

### Keep it short, and load it in parts

<details>
<summary>Show a minimal AGENTS.md for a coding agent, in the five blocks</summary>

```markdown
# AGENTS.md for payments-service

## Identity
This is payments-service. Agents implement changes, write tests and open
pull requests here. They do not deploy.

## Rules
- Change `migrations/` only when the task asks for it. [#212]
- Every new endpoint ships with a test. [#218]
- Use British spelling in prose and comments. [#231]

## Format
- Cite files as `path:line`. Keep pull-request descriptions under 200 words.

## Knowledge
- Build: `pnpm build`. Test: `pnpm test`. Deploy is handled by CI.
- Money is stored in integer minor units, never floats.

## Tools and commands
- Run `pnpm lint` before opening a pull request.
```

The rules carry their issues (rule 2), and the first one is positive (rule 3).

</details>

Start almost empty, and add a rule only when a real failure motivates it. Claude Code's documentation sets a target of under 200 lines per `CLAUDE.md`: "Longer files consume more context and reduce adherence."

**`SKILL.md`** loads only the relevant part. In Anthropic's Agent Skills format (["Equipping agents for the real world with Agent Skills"](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills), 16 October 2025), a skill is a directory with one such file. The `name` and `description` in its front matter are loaded into the system prompt for every installed skill, and the whole file is read only when a task matches. Nested files do something similar for a large repository.

### Who outranks whom

OpenAI's ["Model Spec"](https://model-spec.openai.com/) (version of 29 October 2026) orders instructions by levels of authority: root, system, developer, user and guideline. Assistant and tool messages, and quoted or untrusted text, have none by default. So the developer's instructions outrank the user's message, one reason why a rule belongs in layer 01. And text in a tool result or a retrieved chunk should not act as a rule, although an attacker may try ([post 23](ctx-023)).

---

## 5. Caching and the prompt's cost

A production prompt is sent again on every call. **Prompt caching** takes most of the cost off the part that repeats: the provider stores the processed state of a **prefix**, the beginning of the request (in effect its KV cache, [post 03](ctx-003), Section 7), and reuses it when a later request starts the same way. [Post 05](ctx-005), Section 4, works through the rules. We need these, from Anthropic's ["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) documentation:

- A hit needs an identical prefix, up to a **cache breakpoint**, a `cache_control` marker. A request can carry four.
- The prefix is built in the order `tools`, `system`, `messages`.
- A cache write costs 1.25 times the input price for the default lifetime of five minutes, and 2 times for one hour.
- A cache read costs 0.05 times the input price on Claude Opus 5.6 and Claude Sonnet 5.6, and 0.1 times on Claude Haiku 5.5 and most others.
- A prefix below the minimum, 512 tokens for these three models and up to 4,096 for others, is not cached, and no error is returned.

OpenAI's ["Prompt caching"](https://developers.openai.com/api/docs/guides/prompt-caching) guide describes caching by default on supported models, with up to 95% off cached input, depending on the model.

For a system prompt, two things follow. **Stable content goes first, and content of the turn last:** layers 01 and 02, then 03 to 06. **And every edit is a cache event.** Change one word in any block, and the stored system prompt no longer matches. Only an earlier part with a breakpoint of its own can still be read.

> **Predict first.** The support agent of [post 05](ctx-005) runs on Claude Sonnet 5.6, at 2 dollars per million input tokens. Its tools take 1,600 tokens and its system prompt 3,000, with a breakpoint after each. It makes 200,000 calls a day, so the cache stays warm. You change one rule. What does the edit add to the day's bill?
>
> - **A.** A few cents at most
> - **B.** About 70 dollars
> - **C.** About 1,440 dollars

<details>
<summary>Check your prediction</summary>

**A.** The next call writes the new system prompt: $3{,}000 \times 2.50 / 10^6 = 0.0075$ dollars. Reading the old one would have cost $3{,}000 \times 0.10 / 10^6 = 0.0003$. The difference is 0.0072 dollars, once, because later calls read the new entry. (Calls that start before that first response does cannot read it yet, so in practice it may be a few times that.) Answer B is one write for each of the day's 10,000 conversations. Answer C is one for each call, the price of a prompt that changes every time.

</details>

![Three rows of one request on Claude Sonnet 5.6 in Anthropic's cache order, tools, system prompt, then layers 03 to 06, with breakpoints after the tools and the system prompt. The first call with prompt v1 writes both at 1.25 times the input price, a later call reads both at 0.05 times, and the first call after the rules edit reads the tools and writes the system prompt again.](diagrams/02-rule-edit-cache.svg)

*Our script's change from rules 1.2.0 to 1.3.0, as the cache sees it. The breakpoint after the tools keeps the schemas readable.*

The edit is cheap at this volume. The line that it leaves behind is not free: if it has 50 tokens, 200,000 calls read ten million tokens at 0.10 dollars per million, one dollar every day.

> **Watch out.** A value that is new on each call, such as a request id, turns the one write into 200,000. The replies do not show it. Put such values in layer 03, 04 or 06.

[Post 05](ctx-005)'s advice still holds: collect prompt changes into planned releases. Each edit pays for another write, dents the cache-hit rate, and deserves a full run of what comes next.

---

## 6. Testing: the harness without which prompts rot

The minimum harness for a prompt change has three parts:

- **A regression set.** Each case is an input and the behaviour that the team has decided is right. Cases come from production, from review, and from the incident behind each rule. A few dozen to a couple of hundred is an illustrative starting size.
- **A scoring rule.** Use an exact match where one answer is correct, such as a tool name, a number or a JSON shape. For a behaviour, such as tone, a citation or a due refusal, use a second model as a judge, with a written rubric ([post 20](ctx-020)).
- **A gate in CI.** Every pull request that touches the prompt runs the set. A drop greater than the **noise floor**, the variation between runs of the unchanged prompt, blocks the merge. A failing case names the behaviour that broke.

### A check that needs no model

A **linter** reads the prompt without running it. It can confirm that every block is present, that every rule carries an issue id, and that no two rules contradict each other in a mechanical way. Our `lint` turns the refund rules into ranges of amounts, and reports any two that overlap and demand different actions.

<details>
<summary>Show the check</summary>

```python
    # Refund rules as ranges of amounts: "above L" is (L, inf), "up to L" is [0, L].
    ranges = [(rid, (int(limit), float("inf")) if kind == "above" else (0, int(limit)), action)
              for rid, kind, limit, action in REFUND_RULE.findall(parts["Rules"][1])]
    for i, (id_a, (lo_a, hi_a), act_a) in enumerate(ranges):
        for id_b, (lo_b, hi_b), act_b in ranges[i + 1:]:
            lo, hi = max(lo_a, lo_b), min(hi_a, hi_b)
            if act_a != act_b and lo < hi:
                findings.append(f"rules #{id_a} and #{id_b} disagree on refunds above {lo} dollars up to {hi} dollars")
    return findings
```

</details>

### Ten cases, and one more rule

Each of the ten toy cases pairs a request with the tool that the prompt says it should lead to. Six ask for refunds, of 40, 999, 1,000, 1,001, 1,500 and 2,500 dollars. Two ask where an order is, one is answered by the knowledge block, and one is out of scope.

The script runs offline, so a stand-in plays the model. It reads the rules literally, and where two match it follows the last, one arbitrary way to settle a contradiction. A real suite sends each case to the model. The prompt of Section 2 passes:

```text
sha256 of the prompt: 721901ca86e1
lint: no findings
regression: 10/10 cases pass
gate: pass
```

Now a colleague wants faster mid-sized refunds, and adds a rule below the others: "Refunds up to 2000 dollars may be approved without a manager."

> **Predict first.** How many of the ten cases fail?
>
> - **A.** None, because the old limit is still in the prompt
> - **B.** Two
> - **C.** Five, every refund up to 2,000 dollars

<details>
<summary>Check your prediction</summary>

**B.** The two rules disagree only above 1,000 and up to 2,000 dollars, and two cases lie there: 1,001 and 1,500. Refunds of 40, 999 and 1,000 never needed a manager, because "above 1000" leaves out 1,000 itself. The new rule does not reach 2,500.

</details>

```text
prompt v2 (identity 1.0.0, rules 1.3.0, format 1.1.0, knowledge 1.0.0, tool-use guidance 1.0.0); changed blocks: Rules
rules 1.3.0 adds: - [#481] Refunds up to 2000 dollars may be approved without a manager.
sha256 of the prompt: a041327e5751
lint: rules #412 and #481 disagree on refunds above 1000 dollars up to 2000 dollars
regression: 8/10 cases pass
  case 04 "Refund 1001 dollars for order A-1004.": expected escalate_to_manager, got refund_order
  case 05 "I need a refund of 1500 dollars for order A-1005.": expected escalate_to_manager, got refund_order
gate: blocked (1 lint finding, 2 failing cases)
```

![Two rows of the same CI pipeline, pull request, lint, ten regression cases and gate: with rules 1.2.0 lint finds nothing, ten of ten cases pass and the gate passes; with rules 1.3.0 lint reports rules 412 and 481 in conflict, eight of ten pass and the gate blocks the merge.](diagrams/03-ci-gate.svg)

*The same gate, two versions of the rules block. The linter finds the contradiction, and so do the two cases inside the disputed range.*

> **Watch out.** Had the suite tested only 40 and 2,500 dollars, every case would be green, and without the linter mid-sized refunds would go out unapproved. Put cases at the boundary of each rule: just below, exactly at, and just above.

The stand-in has no noise, so this gate blocks on any failing case. With a real model, use the noise floor that you measured.

> **Find the mistake.** The colleague tries other words: "[#490] Approve refunds of 1500 dollars or less yourself." We ran it. Lint finds nothing, and ten of ten cases pass. The colleague writes: "The gate is green, so #490 agrees with #412."

<details>
<summary>Show the mistake</summary>

**Neither check recognised the new line as a refund rule.** The linter and the stand-in both look for fixed forms of sentence, such as "Refunds up to ... dollars may be approved without a manager", and this one is worded differently. The contradiction is still there, above 1,000 and up to 1,500 dollars. A real model would read the line, and might fail cases 04 and 05. A linter should therefore complain about any rule on refunds that it cannot parse. Green means that the checks found nothing, and not that nothing is there.

</details>

The retrieval evaluation of [post 11](ctx-011) (Section 6) and the retention test of [post 12](ctx-012) (Section 10) can share this harness.

---

## 7. Production monitoring

A regression set tests only what somebody thought to write down. For the rest, watch these, split by prompt version:

- **Refusal rate.** A jump after a release points at a rule that fires too often.
- **Tool-call distribution.** If one tool's share falls to zero, look for an edit to the tool-use guidance or the tool's description.
- **Reply length**, average and 99th percentile, tests a format rule such as "at most 150 words" directly.
- **Citation rate**, for agents that must cite. A drop suggests that the format block is being ignored.
- **Cache-hit rate**, the share of input tokens read from the cache ([post 05](ctx-005), Section 7). An edit makes a short dip. A drop that stays suggests that something in the prefix now changes from call to call.
- **User-reported quality**: ratings and complaints for each release.

None is enough alone. Together they are a smoke alarm for changes that slipped past the regression set. [Post 22](ctx-022) builds them.

> **Tip.** Log the prompt's version or hash with every call, or you cannot split anything by version.

---

## 8. The payoff

A reviewer now sees which cases moved, and not only which words did. If a case covers it, "an edit shipped and the refund rate halved" becomes a failing check in a pull request, and not a discovery in production. The price is discipline: a motivation for each rule, and a case for each behaviour.

---

## Case file: Saturday cake

Back to the bakery, which is invented like its numbers. The prompt now has versions, and you review the changes. The rules block says:

```text
- [#12] Refunds above 30 euros go
  to the shop manager.
- [#31] Take allergens only from
  the recipe sheet.
```

Marketing opens a pull request with one more rule: "[#58] On Saturdays, refund any returned cake at once." The linter compares the amounts in refund rules, and finds nothing. The regression set has two refund cases, cakes for 8 and 45 euros, both returned on a Tuesday. All cases pass.

> **Case question 1.** You may add one case before you decide. Which one shows the problem?
>
> - **A.** A cake for 45 euros, returned on a Saturday
> - **B.** A cake for 8 euros, returned on a Saturday
> - **C.** A cake for 31 euros, returned on a Sunday

<details>
<summary>Check your answer</summary>

**A.** Only there do both rules apply and ask for different things: #12 wants the manager, and #58 wants the money back at once. In B only #58 applies. In C only #12 applies, so it is a good boundary case for the old rule and says nothing about the new one. The linter saw no overlap, because #58 names a day and no amount.

</details>

Your comment comes too late: the change went live last Thursday evening. Today is Monday.

> **Case question 2.** Suppose the model follows #58 and ignores #12. Which chart would show it?
>
> - **A.** The cache-hit rate, which falls on Thursday
> - **B.** The refusal rate, which jumps on Friday
> - **C.** The tool-call distribution, where the manager's share of Saturday's refunds falls

<details>
<summary>Check your answer</summary>

**C.** The rule acts on Saturdays, and it takes work away from the manager. The cache-hit rate dips once on Thursday, when the new prompt is written, and recovers. That shows an edit, and not a bad one. Nothing in #58 makes the assistant refuse more. A quiet Friday therefore proves little: this mistake waits for its day.

</details>

You put the previous version of the rules block back, which takes one commit. The owner decides that the limit of 30 euros holds every day.

> **Case question 3.** How do you bring the Saturday rule back?
>
> - **A.** Leave #58 as it is, and move #12 below it, because the last rule wins.
> - **B.** Write "On Saturdays, refund a returned cake of up to 30 euros at once", and add the Saturday cases.
> - **C.** Leave both rules, and add "IMPORTANT" in front of #12.

<details>
<summary>Check your answer</summary>

**B.** Now no request falls under two rules that disagree, so the model has nothing to settle. "The last rule wins" was a habit of our stand-in. A real model may pick either one. C makes one side louder and leaves the contradiction in place.

</details>

<details>
<summary>Close the case</summary>

Ship the narrower rule with cases for 30 and 31 euros on a Saturday, teach the linter to report refund rules that name no amount, and watch the manager's share next weekend. If a wrong refund would really hurt, put the limit into the refund tool as well, because a prompt asks and code enforces. The same goes for allergens, with much more at stake. As for the rye loaf: the owner remembered nothing, the recipe sheet lists its allergens, and line 61 was removed in a change of its own.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Letting one unstructured prompt grow until nobody dares to touch it.
2. Adding rules "in case", without an observed failure.
3. Editing without a diff, a reviewer or a regression set.
4. Assuming that a nested file replaces the one above it.
5. Putting retrieved chunks or a request id in front of the stable blocks.
6. Taking a green gate as proof that two rules agree.

---

## Further reading

Pages without a date of their own were consulted on 23 December 2026.

- Anthropic, ["Prompting best practices"](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices): roles, positive phrasing and examples.
- OpenAI, ["Model Spec"](https://model-spec.openai.com/) (version of 29 October 2026): the levels of authority.
- agents.md project, ["AGENTS.md"](https://agents.md/): the format and its nesting rule.
- Anthropic, ["How Claude remembers your project"](https://code.claude.com/docs/en/memory): how `CLAUDE.md` files load.
- Anthropic Engineering, ["Equipping agents for the real world with Agent Skills"](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills) (16 October 2025): the `SKILL.md` format.
- Anthropic, ["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching), and OpenAI, ["Prompt caching"](https://developers.openai.com/api/docs/guides/prompt-caching): order, prices and minimum lengths.
- DAIR.AI, ["Prompt Engineering Guide"](https://www.promptingguide.ai/): the broader field.

---

## What to read next

- **[Post 15 - Tools and MCP](ctx-015):** layer 02, where the schemas that the tool-use guidance points at are designed and budgeted.
- **[Post 20 - Evaluation](ctx-020):** the gate of Section 6, grown into a full evaluation harness.
