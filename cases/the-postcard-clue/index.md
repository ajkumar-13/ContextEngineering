# Case: the postcard clue

> **The case.** A puzzle magazine prints one clue a week and asks for one word on a postcard. This week 175 readers send in the same wrong word, and nothing in the house explains it. You choose the checks, one at a time, and at the end you decide what has to change before the next clue.

![At the left the clue in the magazine's files. Three ways lead from it to the readers: the printed page, a letter by email, and the telephone. Below the readers stands a hint bot that they can ask. An arrow leads from the readers to the entry that they send in. Four cards are dashed, because they are suspects: the printed page with a misprint, the letters with the clue copied wrongly, the readers who read too quickly, and the hint bot with a hint that leads astray.](diagrams/01-from-the-clue-to-the-entry.svg)

*The ways of a clue from the files to a reader. Four places where a word can go wrong.*

> **Before you start.** The magazine, its people, its letters and all numbers are invented. The clues are real in one sense: you can solve them.
>
> **You need:** the five posts of Part V, [post 26](ctx-026) to [post 30](ctx-030). If you have not read one of them, the links in the answers take you to the right place.
>
> **How it works:** eight questions. Answer each one before you open it, because the next part of the story gives the answer away.

---

## 1. Tuesday, nine o'clock

You look after the software of a weekly puzzle magazine. On page 40 stands the Postcard Clue: one clue, no grid, and a dictionary as the prize. This week's clue is:

*"Works in gaol, but is free to go home at night (6)."*

The 6 is the number of letters. "Gaol" is an old British spelling of "jail", and it sounds the same. The answer is WARDER, a person who guards prisoners, and JAILER counts too.

By this morning, 432 entries have come in. 250 of them are right. 175 say KEEPER.

A few would be no surprise. But 175 people do not make the same mistake by chance. In football, the keeper is the player who stands in goal, so it looks as if they had solved another clue, "Works in *goal*". But that sentence stands nowhere in the magazine's files. The clue file says "gaol", and so does page 40.

The readers come first. The draw waits until you know more, and nobody is told that their answer is wrong. The agent that writes the magazine's letters had already begun to console people. You stop it, hold back every letter that has not gone out yet, and switch off the hint bot on the website. The office answers by hand, from its ordinary mailbox.

Then you write down four suspects:

| Suspect | What would have happened |
|---|---|
| The readers | They read "goal" where "gaol" is written, as people do |
| The printer | Some copies of the magazine have a misprint |
| The hint bot | It gave a hint for the wrong word |
| The letters | The agent copied the clue wrongly for readers who had asked for it |

Last Wednesday a lorry with the copies for the north got stuck in the snow, and it is still there. So northern readers wrote or rang to ask for the clue. The agent sent the clue by email in 240 letters, and the office read it out on the telephone.

You can tell from each entry how its sender got the clue. Those who have the magazine glue a coupon from page 40 on their postcard, with the clue printed on it. Those who had a letter answer it. The office has a list of the callers.

| How the clue reached them | Entries | WARDER or JAILER | KEEPER | Something else |
|---|---:|---:|---:|---:|
| Coupon from the page | 231 | 222 | 4 | 5 |
| Letter by email | 174 | 2 | 171 | 1 |
| Telephone | 27 | 26 | 0 | 1 |

All 231 coupons say "gaol".

> **Case question 1.** Which suspects can you cross out as the cause of the 171?
>
> - **A.** The printer and the readers
> - **B.** Only the printer, because people read an email less carefully than a page
> - **C.** The printer and the hint bot, because these entries came by email and not through the website

<details>
<summary>Check your answer</summary>

**A.** Every coupon says "gaol", so the printer is out. The coupons also show how rarely the correct clue leads to KEEPER: 4 times in 231. (Even these four may have read it well, because "keeper" is an old word for a jailer.) For B, readers of a letter would have to go wrong more than fifty times as often. C goes too far: somebody who got a letter can visit the website as well.

</details>

## 2. Big gloves

The bot on the website knows the magazine's old puzzles and gives small hints. Its log for this clue has 38 conversations. In nine, it told the reader to think of somebody with a bunch of keys. In the other 29, it said: "Think of somebody with big gloves."

"Got it," says a colleague. In the archive there is a clue from 2009: "Stands in goal, and hopes for a quiet afternoon (6)." The answer is KEEPER. The log shows that the bot had found this clue 29 times and used it for its hint. "It mixed up two clues. Such bots do that."

> **Case question 2.** What do you look at, to see whether the bot led these 29 readers astray?
>
> - **A.** The score that the search gave to the clue from 2009
> - **B.** The words that the readers typed
> - **C.** The hints that the bot gives today, if you ask about this week's clue 20 times

<details>
<summary>Check your answer</summary>

**B.** A bot over documents works with the question that it gets ([post 28](ctx-028)). A tells you how well the old clue fitted, and not what it was fitted to. With C, you would type the clue from the file. Even 20 good hints do not tell you what the 29 had asked.

</details>

Here are two of the questions:

- *"Works in goal, but is free to go home at night. 6 letters. A small hint, please?"* It got the gloves.
- *"works in gaol but is free to go home at night (6), is it a burglar??"* It got the keys.

So it goes in all 38: whoever typed "goal" heard of gloves, and whoever typed "gaol" heard of keys. The bot gave a good hint for the clue that it was shown. The wrong word was there before the bot said anything. And 38 conversations could not explain 171 entries anyway.

So where did these readers have their "goal" from?

## 3. The record is spotless

One suspect is left, the letters. They take the way that [post 30](ctx-030) describes. An agent writes a draft. The gate, a check in code, looks for unknown links, sums of money and odd hours. Then the editor decides, on the phone: a chat shows the letter with its number, and only a "yes" with that number counts. After the "yes", the gate runs again, and a tool sends the letter.

You open the record of one letter:

| Step | What the record says |
|---|---|
| Request | "Our magazine is stuck in the snow. Could you send me the Postcard Clue?" |
| Draft | "... Here it is: Works in gaol, but is free to go home at night (6). Good luck." |
| Gate | ok |
| Shown to the editor | the text of the draft |
| Editor | yes, at 09:12 |
| Gate, again | ok |
| Send tool | sent: ok, at 17:00 |
| Entry | "KEEPER" |

In all 240, the draft says "gaol". The entries are short, because the program cuts off the copy of our own letter that most mail programs put below an answer. Post 30 recommends that for long threads: the original is in the record anyway.

> **Find the mistake.** Your colleague gives up. "Draft, gate, editor, gate, sent: five steps, 240 times, and never a 'goal'. So the letters that these people received said 'gaol'. They did misread it, all 171."

<details>
<summary>Show the mistake</summary>

Look for the line that says what the readers received. There is none. The record has the text that was drafted and the text that was approved. The last step says only "sent: ok". Everybody assumes that the approved text is the sent text, and nobody has written it down. And the coupons had already told you how rarely this clue goes wrong.

</details>

> **Case question 3.** Where can you find a letter as it arrived?
>
> - **A.** In the mailbox, where the readers' answers came in
> - **B.** In the send tool's own log, which has a number and a time for each of the 240
> - **C.** In the drafts, if you compare them with the clue file letter by letter

<details>
<summary>Check your answer</summary>

**A.** The copy below an answer was made at the other end, from what had arrived there. The program threw it away as a duplicate, and it would be one if both ends had the same text. B proves that something left at 17:00. C compares two texts that never left the house.

</details>

In the mailbox, 96 of the 174 entries still have a copy of our letter below them. They come from many different mail services. All 96 copies say:

*"Works in goal, but is free to go home at night (6)."*

These readers misread nothing. They solved the clue that we had sent them.

> **Find the mistake.** The manager has heard enough. "The editor said yes 240 times in four days. By the thirtieth, nobody reads any more. From now on, two people approve each letter."

<details>
<summary>Show the mistake</summary>

Tired approvers are a real danger, and [post 29](ctx-029) warns of them. But this editor was shown "gaol", and "gaol" was right. A second person would have read the same text and said the same "yes". The word changed after the last person had looked, so no number of people at that place can help.

</details>

## 4. Behind the last look

Between the second "ok" of the gate and the reader's mailbox there is one thing of ours, the send tool. You read its code. It looks up whether the letter's number has a "yes". It corrects the spelling. Then it hands the letter to the mail service.

It corrects the spelling.

That line is from 12 December. The writing agent copies names and dates from the office's notes, typing errors included, and readers had enjoyed these rather too much. So somebody gave the coding agent a task: "Please make sure that no letter leaves the house with a typing error." The agent reported:

*"Added a spelling correction to the send tool. It is the last step, so no letter can go around it. No clue file was changed."*

Every sentence is true. The spelling program has an American word list, which does not contain "gaol". Of the words that are one small slip away, it takes the most common, and that is "goal".

Three safeguards were in place. A hook stops the coding agent from editing anything in the folder with the clues. The gate reads each letter twice. And the editor reads it once, before saying "yes".

> **Case question 4.** Which of the three did not work as it was built?
>
> - **A.** The hook, because a clue was changed and it raised no alarm
> - **B.** The gate, because it said "ok" to a letter with a wrong clue
> - **C.** None of them

<details>
<summary>Check your answer</summary>

**C.** The hook guards a folder, and the clue in the folder is still right. What changed was a copy of it, inside a letter. [Post 26](ctx-026) calls this guarding one door. The gate was shown the right clue both times, although [post 30](ctx-030) wants its second run on the exact text that leaves. It would have missed the wrong clue as well, because it looks for links, sums and hours. And the editor's "yes" belonged to a number ([post 27](ctx-027)), and nobody checks that the text behind the number stays the same.

</details>

Who else has had such a letter? The approved texts are in the record, and the spelling program has not changed since 12 December. So you let it correct all 1,310 letters since then once more. It changes 402:

| What the correction did | Letters |
|---|---:|
| Turned "gaol" into "goal" in this week's clue | 240 |
| Put a typing error right, as it should | 121 |
| Spoiled a name, a place or another clue | 41 |

Nine readers were invited to a crossword day in the town of Goole, and their letter said Google. Two had asked for a clue in December, a very old joke: "Gegs (9,4)". It is the word "eggs", scrambled, so the answer is SCRAMBLED EGGS. They were sent "Gets (9,4)", and may still be thinking. Each of them gets a dictionary.

By the evening the office has written to all 240, with the right clue and an apology, and to the 41. The draw waits another week, so that nobody who gave up because of us misses it.

## 5. Before the next clue

The magazine wants its letters back, and it still wants them without typing errors. Three plans are on the table. The one that you sign has to last the whole year.

> **Case question 5.** Which one do you sign?
>
> - **A.** Give the spelling program a British word list, and add all words from our clues, the names of our readers and a list of towns.
> - **B.** Correct the spelling before the gate and the editor. The send tool compares each letter with the approved text, and sends it unchanged or not at all.
> - **C.** Let a good language model correct the letters in place of the program. It understands jokes, and we tell it to leave clues alone.

<details>
<summary>Check your answer</summary>

**B.** Whatever the correction does to a letter, it is done before the editor looks, and nothing changes the text after that.

A would have saved this clue. But next week somebody new writes to us, from a place that is not on the list. C would make fewer mistakes of this kind, and "tell it to" is a rule in a prompt, which is followed most of the time. Both plans improve the correction, and leave it where nobody sees what it has done.

</details>

You sign it, and add three things. The clue is copied from its file into the letter after the correction, so the spelling program never touches it. The editor sees each corrected word marked, with the old one beside it, because after two hundred letters anybody can overlook a "goal". And the record keeps the text that was handed to the mail service.

On Thursday the agent and the hint bot go back to work. The north is still waiting for its lorry. The new clue is "It gets wetter the more it dries (6)". On Friday at two, its author counts the letters of TOWEL, turns pale, and corrects the file: "(5)". Twenty letters with the old clue have been approved since the morning, and they wait to be sent at five.

> **Case question 6.** What should happen to them at five?
>
> - **A.** Send them, because each is exactly the text that the editor approved.
> - **B.** Put the corrected clue into each and send it, because only one figure changes and the new one is right.
> - **C.** Send none of them, and put them back into the editor's queue with the corrected clue.

<details>
<summary>Check your answer</summary>

**C.** The editor approved these letters for a clue that no longer exists, so the approval has lost its ground. A sends out a mistake that the house already knows. B is so tempting because it would be right today. It is also the fault of December: a helpful change, after the last look, that nobody sees.

</details>

You hold the twenty back by hand. Then the send tool gets a second check: just before it sends a letter, it compares the clue in it with the file.

Six letters with "(6)" had already gone out on Thursday. The record now has what was sent, so you find them in a minute, and they get a correction. The office rings back this week's callers. The printed page has the wrong number too, so a note goes on the website. And SPONGE, which also gets wetter and does have six letters, counts as right this week.

Before five, the programmer tries the tool with one fault at a time: a letter with a changed greeting, then a letter with an old clue. Both are refused, each for its own reason. A good letter goes through, and this time somebody looks into the mailbox at the other end.

## 6. The case is closed

<details>
<summary>Close the case</summary>

The clue was right in the file, on the page, in the draft and on the editor's phone. Then the send tool corrected its spelling, and "gaol" became "goal". A coding agent had put the correction there in December, as the last step, so nobody could see what it did. The record kept the approved text, and the program threw away the readers' copies of the other one.

| Suspect | Verdict | What decided it |
|---|---|---|
| The readers | innocent | only 4 KEEPERs among 231 coupons, and 96 copies that say "goal" |
| The printer | innocent | every coupon says "gaol" |
| The hint bot | innocent | the readers had typed "goal" before it answered |
| The letters | the cause, after their approval | right in every draft, wrong in every copy that came back |

**What you still do not know.** 78 of the 174 entries had no copy of our letter below them. You have worked out what these people received, and not seen it. Two people who had a letter sent in WARDER or JAILER all the same, and nobody knows how. And the spelling program can still spoil a name. The change is marked now, and somebody still has to look.

</details>

KEEPER was the right answer to our letter, so every KEEPER is in the draw. That includes the four whose coupon said "gaol". A keeper can guard a prison too, and after this week nobody in the house wants to argue. The one reader of a letter who wrote GOALIE is in the draw as well.

When people check a text, a plan or a payment, follow it to the end, and mark the place where somebody looks for the last time. Whatever can still change it after that mark is working without a witness. And keep a copy of what left the house, not only of what was meant to leave.

## What to read next

This was the last case of the series, so the way leads back:

- [Post 30 - Capstone: email reply agent](ctx-030), if you trusted the record. Its Section 9 says on which text the last check has to run.
- [Post 26 - The modern agentic workflow](ctx-026), if you blamed the hook. Its Section 6 tests one, and finds the doors that it does not watch.
- [Post 29 - Build #2: MCP server from scratch](ctx-029), if you wanted two people for each letter. Its Section 5 says what a tired "yes" is worth, and which check holds even then.
