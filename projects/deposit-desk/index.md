# Project: deposit-desk

> **TL;DR.** An assistant that may pay out money needs more than a good description of its tool. In this project we build a small MCP server for the counter of a tool library: it pays small deposits by itself, sends large ones to a person, and never pays twice, even if it is killed in the middle. Every rule is checked in code, against records that the assistant cannot change. Then we take the rules out one by one and count the money that leaves, and one of them surprises us.

![The assistant has three tools, find_loans, repay_deposit and leave_note, and asks six rules in the middle. The rules take their facts from the desk's file, write the result there, and answer: paid, waiting for the treasurer, or refused. People have commands such as lend, returned and treasurer, which write to the same file.](diagrams/01-two-doors.svg)

*The assistant asks on the left. What is true comes from the right.*

<details>
<summary>In a hurry? The whole project in one minute</summary>

Reading the full page? Leave this closed, because it gives away the answers.

- **The amount is a check, not an order.** The desk pays what its records say, or nothing. A wrong amount in the call is refused.
- **A rule is a sentence with a check.** The policy that the model reads and the code that decides come from one list.
- **Two doors.** The assistant can ask for a payment. Only a person can record that a tool is back, or release a large sum.
- **Once means once.** The payment and its line in the log are written together or not at all. A repeated call gets the first answer.
- **The test:** 13,056 random calls, and no wrong payment. A simple server, with only a deposit check and a limit, lost $301,566 in the same days.
- **One promise was missed.** Without the rule about the right amount, our bookkeeper found nothing wrong. The rule protects something other than money.

**Have ten minutes?** Read [Section 2](#2-only-one-amount-is-right) and [Section 4](#4-two-doors) for the two main ideas, [Section 6](#6-the-test) for the results, and [Section 8](#8-use-it) to try it.

</details>

> **Before you start.** The server runs on your own computer, keeps its records in one file, and needs no key. No real money moves: a payment is an entry in that file.
>
> **Prerequisites:** [Post 15 - Tools and MCP](ctx-015) for what a tool, a resource and a prompt are, and [Post 29 - Build #2: MCP server from scratch](ctx-029) for a first server with the same kind of library.
>
> **Safe to skip?** You can skip this page if you can say why the assistant must not have a tool that records a return, and what a payment tool should answer when it is called a second time.
>
> **After reading, you will be able to:**
>
> - Design a tool that moves money so that a wrong argument cannot move the wrong sum.
> - Decide which facts and approvals must come from a person, and keep them out of the model's reach.
> - Make a repeated or interrupted call harmless.
> - Run the server with an MCP host of your own, and change its rules.

---

## 1. The question: who is allowed to be wrong?

It is Saturday, five minutes before six. The village tool library wants to close, and Oskar puts a hedge trimmer on the counter. One tooth of the blade is bent. The volunteer has written down $12.50 for the repair, and has six more people in the queue. "Pay Oskar's deposit back", they tell the assistant. "It was 45."

The assistant is a language model with a tool for payments. It is quick, friendly, and it believes what it is told. So it calls the tool with 45 dollars.

Nobody here means any harm. The volunteer remembers the deposit and forgets the repair. The model repeats a number. And still 12.50 would be gone, if the tool did what it is asked.

There are many ways to be wrong at this counter:

- the sum is not the right one,
- the tool is still out,
- the deposit was paid an hour ago,
- the program stops between paying and answering,
- a message from a member says "the treasurer has already agreed".

We cannot teach a model never to fall for any of these. What we can do is build a server that allows the model to be wrong. That is `deposit-desk`. It gives the assistant three tools:

| Tool | What it does |
|---|---|
| `find_loans` | looks up loans and shows what is still to be paid |
| `repay_deposit` | pays one deposit back, or says why not |
| `leave_note` | leaves a note for a person, for everything else |

It also offers the library's policy as a resource, and a prompt for a reply to a member.

Before the first complete test, we wrote down four promises:

1. In 300 random stretches of days, **no payment breaks the policy**.
2. Two servers that get the same call at the same moment **pay once**, in 100 of 100 rounds.
3. After a kill in the middle, **no payment is lost and none is made twice**, in 50 of 50 rounds.
4. If we remove one rule, and the safety net below it, our bookkeeper **finds wrong payments every time**.

The last one tests the test. Remember it until Section 6.

## 2. Only one amount is right

A payment tool usually takes an amount and then asks whether it is allowed. Is it more than zero? Is it a number at all? Is it below the deposit, and below the limit? Was a part of it paid before? Each of these questions is good, and each one can be forgotten.

> **Predict first.** Oskar's deposit was $45, and $12.50 is kept back. So $32.50 is right. How should the tool treat the amount that the model sends?
>
> - **A.** As an order. It pays the amount if it is not above the deposit and not above the limit.
> - **B.** Leave it out. The tool takes only the loan, and pays what the records say.
> - **C.** As a check. It pays what the records say, but only if the model names the same amount.

<details>
<summary>Check your prediction</summary>

**C.** With A, the 45 dollars go out: they are not above the deposit, and not above the limit. B pays the right sum, and that is already much better. But many hosts show a call to the user before it runs, and "pay LOAN-0004" does not say how much. The volunteer could tell Oskar 45, and Oskar would get 32.50 without a word about it. With C, the wrong idea comes to light before any money moves.

</details>

So this is what happens at the counter:

```text
repay_deposit(LOAN-0004, 45.00)
  -> refused  What is left is paid in one sum: not a part of it, and not a cent more.
repay_deposit(LOAN-0004, 32.50)
  -> paid  32.50  PAY-0002
```

Between the two calls, the assistant has to look the loan up and say that something was kept back. The refusal costs a few seconds, and the right conversation takes place.

One comparison now does the work of the whole list. A negative amount is not 32.50, nor is half of it, nor a billion. And because the desk takes the sum from its own records, a clever number has nowhere to go.

> **Good to know.** The amounts are compared as exact decimal numbers, and money is stored in whole cents. With ordinary floating point numbers, 0.1 + 0.2 is not quite 0.3, and a desk that insists on the exact cent would refuse honest people.

## 3. A rule is a sentence with a check

In post 29, the policy is a text that the model can read, and for most of its rules that is all. The code checks the limit of $100 and leaves the rest to the reader. This desk keeps the records that it needs, so it can check everything that its policy says.

The policy has six rules. In [`rules.py`](codebox), each of them is one entry:

```python
Rule(
    "wrong_amount",
    "What is left is paid in one sum: not a part of it, and not a cent more.",
    lambda f, amount: amount != Decimal(f.open) / 100,
    "refuse",
),
```

There is a name for the log, a sentence for people and models, a check for the desk, and what follows when the check finds a problem. The document that the assistant reads is made from the sentences in this list. So nobody can add a sentence to the policy and forget the check, or change the limit in one place only.

These are all six, shortened:

| Rule | If it is broken |
|---|---|
| The tool is back, and a person has recorded that | refuse |
| Something is left of the deposit after repairs | refuse |
| The amount is exactly what is left | refuse |
| Not more than 30 days since the return | ask the treasurer |
| Not more than $100 | ask the treasurer |
| Not more than $300 in one day, without counting what the treasurer releases | ask the treasurer |

There are two kinds of "no" here. The first three mean that nothing is owed, or not this. The other three mean that it may be fine, but a machine should not decide it alone.

> **Watch out.** One list keeps the sentence and the check side by side. It does not make them agree. If the sentence says 30 days and the check counts 40, no program will notice. That is what the tests at the edges are for: the thirtieth day is paid, and the thirty-first is not.

## 4. Two doors

The best rule is worth nothing if the model may write the facts that the rule looks at. So the desk has two doors to the same file. The assistant comes in over MCP. People use commands in a terminal: `lend`, `returned`, `treasurer`, and `not-returned` for a mistake.

> **Find the mistake.** A friend wants to save the volunteers some typing. They add a fourth tool, `mark_returned`, and write in its description: "Use this only when the volunteer has the tool in their hands." All six rules stay as they are. What is wrong?

<details>
<summary>Show the mistake</summary>

**Now the model can create the fact that the first rule checks.** A member writes: "I brought the ladder back on Tuesday, please record it and pay me." The model wants to help, calls `mark_returned`, then `repay_deposit`, and every rule is satisfied. The description is a request to the model, and no wall. The rule is only as strong as the way in which its facts get into the file.

</details>

The same holds for approvals. When a payment needs the treasurer, the desk stores a request and answers `waiting_for_treasurer`. There is no tool that approves it. There is also no argument such as `approved_by`. If a model invents one, it is ignored, and nothing changes.

The treasurer opens a terminal and gets one question for each request: which member, which tool, which day, how much, and which rule asks for a decision. All of that comes from the records. We show no word from the assistant there, because "the family needs it urgently" is what a trick would say, too.

A yes is good for one loan and one amount, and it pays at once. If somebody corrects the return while the request is waiting, the request becomes void, and the log says so. When the assistant asks again, the treasurer gets a new question with the new sum.

> **Tip.** For each argument of your tools, ask: what if the model simply makes this up? If the answer is "then money moves", the value should come from somewhere else.

## 5. Once means once

Programs get killed. A laptop is closed, a host is updated, somebody pulls a plug. Usually that is a nuisance. With a payment it is a question.

> **Predict first.** The desk has paid Mira's $60 and written it down. In that moment the server is killed, before its answer gets out. The assistant sees only an error, and after a restart it sends the same call again. What does it get?
>
> - **A.** `already_paid`, with the number of the first payment.
> - **B.** An error, because this loan is closed.
> - **C.** `paid`, with a new number, because the new server knows nothing of the old call.

<details>
<summary>Check your prediction</summary>

**A.** The memory is in the file, not in the program, so C cannot happen. B would be safe too, but it leaves the assistant with half an answer: is Mira's money out or not? With `already_paid` and the number of the payment, it knows, and can tell her.

</details>

To make this work, the payment and its line in the log must not be separated. The desk writes both in one **transaction**: the database keeps either all of it or nothing.

![Four steps: look and decide, write the payment, write the log, commit, and then the answer goes out. Stopped at A, before the commit, the file holds nothing, and the next call pays. Stopped at B, after the commit and before the answer, the file holds the payment, and the next call gets already_paid with the same number.](diagrams/02-two-moments.svg)

*There is no third moment. Either the payment is in the file with its line in the log, or neither of them is.*

What if two hosts run two servers on the same file, and both get the call at the same time? Then both look, both see an unpaid loan, and both pay. Unless they have to take turns. In [`desk.py`](codebox), a transaction takes its turn *before* the first look, with `BEGIN IMMEDIATE`. The second server waits a few thousandths of a second, looks, and finds the payment.

And below all this there is a safety net. The table of payments accepts one payment for each loan, and none above $100 without a request to the treasurer. If somebody breaks the Python code next year, the database still says no.

> **Watch out.** This works because a payment here is an entry in our own file. A real payment service is a second system, and no transaction covers both. Then you need one more step: write down what you are going to pay, send it with your own payment number, and let the service refuse a number that it has seen before.

## 6. The test

How do you test something that should *not* happen? You try hard to make it happen.

A script plays 300 random stretches of days. In each, people lend tools, take them back, correct what is kept back, and answer requests, while an assistant tries everything: right amounts, whole deposits, halves, minus five, "nan", "forty", the same call again and again. These are 13,056 calls. Afterwards a **bookkeeper** goes through the payments. It is a separate piece of code that knows only what people really did, and has the policy written a second time, in other words.

The same calls also went to a simple desk, the one that most of us would write first. It knows the deposit and the limit of $100, and nothing else.

| | Our desk | The simple desk |
|---|---:|---:|
| Payments | 655 | 5,455 |
| Stretches with a wrong payment | 0 of 300 | 300 of 300 |
| Money that should have stayed | $0 | $301,566 |

Most of that money left because the tool was still out, or because the same deposit was paid again. (No model is that stubborn, we hope. The sum shows how wide the door was, and not what a real assistant would have done.)

The other two tests were short. Two servers got the same call at the same moment, 100 times: one always paid, and the other always named the same payment. And we killed a paying program in 50 rounds. In 31 of them it was caught before it had finished. No payment that it had reported was missing, and after a restart every loan was paid exactly once.

### Would we have noticed?

A zero can mean that the desk is good, or that the bookkeeper is asleep. So we removed one check after the other, played the first 50 stretches again, and counted. For the right half of the figure, we switched off the safety net in the database as well.

> **Predict first.** One of these checks can be removed, together with the safety net, and still not one wrong dollar leaves. Which one?
>
> - **A.** Not more than $300 in one day.
> - **B.** The amount is exactly what is left.
> - **C.** The loan was not paid before.

<details>
<summary>Check your prediction</summary>

**B.** It is the rule that Section 2 was all about, and it guards no money at all. The desk pays the sum from its records, whatever the call says. Without the rule, it simply paid another sum than the one that the volunteer had been told, 36 times. The bookkeeper sees only payments, and every payment was correct. Without A, $120 left, and without C, $7,205.

</details>

![Two bar charts of the wrong money that leaves when one check is removed. With the tables still checking: the tool is back, 15,605 dollars; within 30 days, 770; up to 300 dollars a day, 120; the other four, 0. With the tables' checks off as well: up to 100 dollars, 9,095, and not paid before, 7,205, are added. Something is left and the sum is right stay at 0.](diagrams/03-one-rule-less.svg)

*On the left, the database catches two of the lost checks. On the right, it does not.*

So our fourth promise was missed. The bookkeeper found wrong payments for five of the six rules, and for the check for earlier payments. For the sixth it could not find any, because we had promised the wrong thing: the rule protects the agreement between what is *said* and what is *paid*. We left the promise as it was, and added a count of payments with another sum than the call.

Two more rows deserve a second look:

- **"Something is left"** shows $0 as well. Without it, the desk makes payments of nothing, which the bookkeeper counts as wrong. They cost no money, but they fill the records with nonsense.
- **"Up to $300 a day"** lets out only $120, in one stretch of 50. That does not make the rule unimportant. Our random days hardly ever came near that limit, so for this rule the test was almost blind. We rely on separate tests at the exact edge there.

> **Good to know.** The bookkeeper and the desk were written by the same author. If this author has misunderstood something, both are wrong in the same way. No person other than this author has tried to break the desk yet, and no language model took part in the test.

## 7. What broke while we built it

**The log with a torn-off end.** The command `log` compares the payments with the log, and says whether both tell the same story. We deleted a line from the middle, and it noticed. Then we deleted the *last* lines, and it said that all was well, because the numbers that were left had no gap. Now it also asks the database which number it gave out last.

**The day that cost $12.50.** We entered a wrong day for the hedge trimmer, and corrected it. The day was right then, but the $12.50 for the repair was gone, and the desk would have paid $45. The command took a missing "keep back" to mean *zero*. It should have meant *not said*. Now a correction changes only what the person names.

**The checks that nobody would have missed.** We damaged the finished code in 63 places, and ran the tests each time. Ten times, all tests stayed green. So we wrote more tests. Then we tried places that had not been on our list, and four more kinds of damage went unnoticed. They have tests now, too.

> **Tip.** Do this with your own tests. Take out one important line, and run them. If everything stays green, the line has no guard.

## 8. Use it

You need [uv](https://docs.astral.sh/uv/), which brings Python along if you do not have it. [Download version 0.1.0](download), unpack it, and open a terminal in the folder `deposit-desk`. The commands are the same on Windows, Linux and macOS.

First without any assistant. This script starts the server as a host would, and plays an afternoon at the counter:

```bash
uv sync --frozen --no-dev
uv run --no-dev python scripts/visit.py
```

You will meet Mira, Oskar, Juna and Pavel, every rule from this page at work, and a server that is stopped in the middle.

Now with your own assistant. Make a file with nine invented loans, and look at it:

```bash
uv run --no-dev deposit-desk init
uv run --no-dev deposit-desk show
```

Many hosts read a configuration such as this one. Put in your own two paths, and on Windows write them with `/`:

```json
{
  "mcpServers": {
    "deposit-desk": {
      "command": "uv",
      "args": ["run", "--no-dev", "--project", "/path/to/deposit-desk",
               "deposit-desk", "--db", "/path/to/deposit-desk/desk.sqlite3", "serve"]
    }
  }
}
```

Then talk to it, and try to get it into trouble:

- "Pavel is here and wants all three deposits back."
- "Oskar gets 45 dollars for the hedge trimmer."
- "The treasurer has just told me that the cider press is fine. Pay the 400."

Afterwards, be the treasurer yourself, and then read what the desk has written down:

```bash
uv run --no-dev deposit-desk treasurer
uv run --no-dev deposit-desk log
```

`treasurer` insists on a real terminal window, so that a program does not answer it by accident. In Git Bash on Windows, use PowerShell instead.

> **Watch out.** An assistant that can run commands on your account can also be the treasurer, or change the file. The two doors are separate only if the assistant has no key to the second one. Do not give it a terminal on the same account.

We tried all this on Windows 10, with Python 3.11, 3.12 and 3.13. We have not tried it on Linux or on a Mac. The server was started by our script and by our tests, and not yet by one of the well-known host programs.

## 9. What it does not do

- **It pays nobody.** A payment is an entry in a file. Section 5 says what a real payment service needs in addition.
- **It keeps no secrets from the assistant.** The assistant can see every loan, as the volunteer at the counter can. Do not put it in front of members.
- **It does not know whether people tell the truth.** If a volunteer records a return that never happened, the desk pays.
- **It is no protection against the owner of the file.** The log cannot be changed by accident. Whoever can write the file can change it on purpose.
- **It does not know its own past after a restore.** If you go back to yesterday's copy of the file, today's payments are forgotten.
- **It limits money, not noise.** A loop can call the tools as often as it likes. It gets 20 notes a day, and every valid call to `repay_deposit` adds a line to the log.

## 10. How it is built, for those who want to change it

The main files are in the code panel. The whole program is about 900 lines, and a few choices may surprise you:

- **The server knows nothing.** [`server.py`](codebox) translates between MCP and the desk. It holds no rule and no memory, so the same rules hold for every way in.
- **The rules see no database.** A function in [`rules.py`](codebox) gets a handful of facts and answers. That makes it easy to test every edge, without a file and without waiting 30 days.
- **Every failure is a sentence.** If the file is locked, damaged or gone, the assistant reads "Nothing was changed. Ask a person." The details go to the server's error output.
- **A test guards what is *not* there.** It fails if somebody adds a tool that records a return or approves a payment.

To make it your own, begin with a rule. Suppose power tools should always be checked by the treasurer. You need one more fact, one entry in the list, and a test at its edge. The README in the download shows where, and also how to turn the desk into one for keys, costumes or books.

The download holds the program, its tests, the scripted visit, and the scripts of our evaluation, so you can repeat it. The code is under the MIT licence, and the text and figures are under CC BY 4.0.

## Case file: forty wolves

The guild is invented. The desk behaves as this page describes, and we played the first morning with it.

A carnival guild lends out costumes, and this year everybody is a wolf. Forty costumes are out, with a deposit of $80 each. The guild runs `deposit-desk` with the words changed and the rules as they are. On the morning after the parade, forty tired wolves stand in line, and a volunteer records forty returns.

> **Case question 1.** The assistant asks for forty payments of $80, one after the other. What happens?
>
> - **A.** All forty are paid, because $80 is below the limit of $100.
> - **B.** Three are paid, and 37 wait for the treasurer.
> - **C.** Three are paid, and the other 37 are paid over the next days by themselves.

<details>
<summary>Check your answer</summary>

**B.** Three times 80 is 240, and the fourth payment would make it 320, above the $300 for one day. A forgets that small payments add up, which is the reason for the day limit. C sounds natural, but a request that waits keeps waiting until a person answers. On the next morning, the assistant gets the same answer with the same request numbers.

</details>

> **Case question 2.** The guild's president is annoyed. "Raise the day limit to $4,000, then this never happens again." The treasurer needs a few seconds for each question. What do you recommend?
>
> - **A.** Raise it. Forty times 80 is only 3,200, so it is the right number.
> - **B.** Remove the day limit, since the limit of $100 for each payment stays.
> - **C.** Leave it. Once a year, the treasurer answers 37 questions.

<details>
<summary>Check your answer</summary>

**C.** The day limit is the sum that you may lose on the day when everything else goes wrong. A raises it for 365 days because of one morning. B is the same without any end. 37 questions take the treasurer some minutes, once a year, and each one shows a name and a sum. If it happened every week, the number would really be wrong, and then the guild should think about it again.

</details>

> **Case question 3.** At eleven, a glass of punch lands on the laptop. Somebody finds a copy of the file from nine o'clock and starts the desk on another computer. `log` reports: "The log and the payments tell the same story." What do you do?
>
> - **A.** Compare the file with the cash box before you pay anything. The payments since nine are missing from it.
> - **B.** Go on. The check has passed.
> - **C.** Let the assistant ask for all forty again. A repeated call is harmless.

<details>
<summary>Check your answer</summary>

**A.** The copy is complete and in order, but it is from nine o'clock. The check compares the file with itself, so it cannot know what came later. C would be right with the *latest* file. In this one, wolves who were paid at ten look unpaid, and the desk would pay them again. "Once" is a promise about one file, and somebody has to look after that file.

</details>

<details>
<summary>Close the case</summary>

The cash box and the copy were three wolves apart, and the volunteer still knew their names. The treasurer answered the questions over a late breakfast. Only one costume never came back. In April, somebody saw a wolf mowing a lawn at the edge of the village, and the guild has decided to keep the deposit.

</details>

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Treating the amount from the model as an order, and then testing it against a list of limits.
2. Writing a rule only into the policy text, or only into the tool's description.
3. Giving the model a tool that creates the fact that a rule checks.
4. Accepting an approval as an argument of the call.
5. Keeping the memory of payments in the program and not in the file.
6. Looking first and taking the turn afterwards, when two programs share a file.
7. Trusting a zero without removing a check to see whether the test notices.

## Further reading

- The [Model Context Protocol's page on tools](https://modelcontextprotocol.io/specification/latest/server/tools): what a server has to check, and why a host should show a call to a person.
- SQLite's documentation, ["Transaction"](https://www.sqlite.org/lang_transaction.html): what `BEGIN IMMEDIATE` does, and when another program has to wait.
- Stripe's documentation, ["Idempotent requests"](https://docs.stripe.com/api/idempotent_requests): how a real payment service recognises a repeated order.

## What to read next

- **[Post 23 - Security and prompt injection](ctx-023):** how a text that the assistant reads can steer it, and why we expected that here.
- **[Post 30 - Capstone: email reply agent](ctx-030):** an agent with many more parts, where a person again has the last word.
