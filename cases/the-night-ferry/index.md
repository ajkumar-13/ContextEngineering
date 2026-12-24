# Case: the night ferry

> **The case.** A perfume called Night Ferry should smell of the sea, with a little smoke far away. This batch smells as if the ferry were on fire. The assistant that wrote the batch sheet names the right formula card as its source, and the amount on the sheet stands on no card. You follow the number back, and at the end you decide how sheets are written from now on.

![Five cards in a row, joined by arrows: the archive with the scanned formula cards, the search, the assistant that talks with the perfumer, the helper that writes the batch sheet, and the bench where the amounts are weighed. Under four of the cards stands a suspect: the scan under the archive, the summary under the assistant, the helper and the bench under their own cards.](diagrams/01-from-the-archive-to-the-bench.svg)

*The way of an amount, as the workshop describes it. Each suspect stands at the step where it could spoil the number.*

> **Before you start.** The workshop, its people, its perfumes and all numbers are invented. So is smoke oil, and the limit for it is this workshop's own rule. Nothing here is advice about what is safe on skin.
>
> **You need:** the seven posts of Part II, [post 07](ctx-007) to [post 13](ctx-013). The links in the answers take you to the right one.
>
> **How it works:** nine questions. Answer each one before you open it, because the next part of the story gives the answer away.

---

## 1. Monday, half past eight

You look after the software of a small perfume maker. The house keeps its formulas on blue cards in a drawer, and the oldest card is from 1931. Last summer all cards were scanned, and since September an assistant works with them. The perfumer says "Night Ferry, 3,000 grams", and the assistant takes four steps:

1. A search finds the formula in the archive.
2. The assistant gives the formula and the weight to a helper, a sub-agent with a window of its own.
3. The helper calculates every amount. It rounds up to the next tenth of a gram, because the balance shows nothing smaller and nobody wants a sheet that says 0.0.
4. The finished white sheet goes to the bench, and a copy is filed in the archive, as the house has always filed its papers.

On Friday the bench mixed 3,000 grams of Night Ferry for the spring fair. This morning the perfumer compared the batch with the bottle that is kept as a reference, and called you. Card 47 says 1.5 grams of smoke oil for 1,000 grams of perfume. For 3,000 grams that makes 4.5. The sheet says 10.0.

This is more than a matter of taste. Smoke oil can irritate the skin, and the house has a rule: at most 3 grams in 1,000. The batch has 3.3. So you act before you search. The vat is sealed. Nothing that was mixed from one of the assistant's sheets is sold for now, and the testers leave the counter. The shop rings everybody it knows to have bought such a bottle since September: please do not use it until we call again. A notice on the door and the website says the same.

Then you write four suspects on a sheet of paper:

| Suspect | What would have happened |
|---|---|
| The bench | Somebody weighed the wrong amount, or took another bottle |
| The scan | The old handwriting on card 47 was misread |
| The summary | The perfumer's long talk with the assistant was summarised on Friday, and something got lost |
| The helper | It calculated wrongly |

The search is not on your list. The sheet says "Source: card 47", and that is the right card.

Friday has left two traces. The balance printed 10.0 grams and the number of the bottle, the one that has been in use since last summer. And the log has the message that the assistant sent to the helper:

| Line | Message to the helper |
|---:|---|
| 1 | Night Ferry, for 90 g. Source: card 47 |
| 2 | Cedar 7.2, orange flower 4.4, amber 1.8, vanilla 0.3, smoke oil 0.3 |
| 3 | Fill up with alcohol. Write the sheet for 3,000 g |

> **Case question 1.** What do the printout and the message tell you?
>
> - **A.** The bench did as the sheet said, and the helper calculated wrongly.
> - **B.** The bench did as the sheet said, and the helper calculated correctly.
> - **C.** The bench and the helper were right, so the model made the 0.3 up.

<details>
<summary>Check your answer</summary>

**B.** The helper was told 0.3 grams for 90, and $0.3 / 90 \times 3{,}000 = 10.0$. The number was already wrong when it arrived. That is the advantage of a clean contract ([post 13](ctx-013)): you can read what went in and what came out. C may be true, and nothing shows it yet. Before you say that a model invented something, look at what it had read.

</details>

## 2. "Source: card 47"

Two suspects are gone. A colleague would like to finish before the coffee is cold.

> **Find the mistake.** "The message names its source, and the source is card 47. So the 0.3 comes from card 47. The card is from 1931 and written by hand, and the scan got a figure wrong. Let's buy a better one."

<details>
<summary>Show the mistake</summary>

Read the first line of the message again. The formula there is for 90 grams, and the card is written for 1,000. A misread figure can spoil one amount. It does not rewrite the weight of the batch and all five ingredients to match.

The source line does not help either. "Card 47" is a piece of text, and any paper that mentions the card can carry it. [Post 11](ctx-011) says it about citations: one that exists can still be wrong. This one tells you which perfume is meant, and not which document the assistant had read.

</details>

You still check the scan, and lay the blue card beside the text that was made from it. The weight, 1,000 grams, and all five amounts agree.

So the archive has the right card, and the helper received something else. Between the two lies Friday morning. The perfumer had been talking with the assistant since eight, about the fair, about bottles and about the smell of ferries. At eleven the application summarised the talk to save room. At half past eleven the perfumer asked for the sheet. The full talk is still in a log, and there is a copy of the archive from Thursday night.

> **Case question 2.** How do you find out whether the summary is to blame?
>
> - **A.** Count how many key facts the summary kept, as a percentage.
> - **B.** Read the summary, and see whether a wrong amount stands in it.
> - **C.** Repeat the request for the sheet, with the summary and with the full talk in its place.

<details>
<summary>Check your answer</summary>

**C.** Only the summary changes, so a different result would come from the summary. A is a good test for a summary prompt ([post 12](ctx-012)). But a summary that keeps 95 percent can still have lost the one sentence that mattered. B finds a wrong amount. It misses the other kind of damage: a sentence that is no longer there, such as "take the old card, please".

</details>

A model can answer the same request in different ways, so you repeat it ten times with the summary and ten times with the full talk, each time on Thursday's copy of the archive. All twenty messages to the helper say 0.3 grams for 90. The summary lost one of the perfumer's jokes, and it did not change the amount.

You have crossed out all four suspects, and it is not yet ten o'clock.

## 3. What the search brought

One step is left that nobody suspected. The log has the first five results of Friday's search:

| Place | Text in the archive | Written for | Smoke oil |
|---:|---|---:|---:|
| 1 | Night Ferry, card 47, March | 90 g | 0.3 g |
| 2 | Night Ferry, card 47, January | 130 g | 0.3 g |
| 3 | Night Ferry, card 47, October | 100 g | 0.2 g |
| 4 | Night Ferry, card 47 | 1,000 g | 1.5 g |
| 5 | Harbour Morning, card 12 | 1,000 g | none |

There is the 0.3 for 90 grams. Nobody made it up. It stands in the archive, on a text that names card 47, three places above the card itself.

You also read the settings. The search gives recent texts a small bonus. Then it removes near copies, to save tokens: when two texts are almost the same by their vectors, only the better placed one goes on. And the system prompt contains a sensible rule: "If two sources disagree, say so."

> **Case question 3.** These four texts disagree. Why did the assistant not say so?
>
> - **A.** It never saw two of them side by side.
> - **B.** It saw them all, and it preferred the newest one.
> - **C.** The reranker is too weak, because it put the card in fourth place.

<details>
<summary>Check your answer</summary>

**A.** The four texts have the same name and the same ingredients in the same order. Only the figures differ, and to an embedding that is usually a small difference. So the search took them for copies. The log confirms it: only the first of the four went on to the assistant, and the blue card was dropped. [Post 09](ctx-009) recommends this step, and for copies it is right. Here it removed the evidence.

B cannot be, because three of them never reached the window. No rule in a prompt can make a model compare what it was not given. C is the popular purchase. A reranker judges how well a text fits the request, and all four fit. It cannot know that one of them is the original.

</details>

## 4. Four papers, one card

You print the four texts for the perfumer, who looks at the first three and says: "But those are not formulas. Those are ours."

They are batch sheets. On paper, cards are blue and sheets are white, and in ninety years nobody has confused them. The computer was never told about the colours.

Now you know what the assistant read. But why is the number wrong? A sheet for 90 grams should be as good as a card for 1,000. You compare Friday's sheet with the card, ingredient by ingredient:

| For 3,000 g | By the card | On Friday's sheet | Sheet divided by card |
|---|---:|---:|---:|
| Cedar | 240.0 g | 240.0 g | 1.00 |
| Orange flower | 144.0 g | 146.7 g | 1.02 |
| Amber | 55.5 g | 60.0 g | 1.08 |
| Vanilla | 6.0 g | 10.0 g | 1.67 |
| Smoke oil | 4.5 g | 10.0 g | 2.22 |

> **Case question 4.** Which story leaves this pattern?
>
> - **A.** Somebody made the perfume stronger on purpose, one sheet after another.
> - **B.** Each sheet was calculated from the sheet before it, and rounded up every time.
> - **C.** Lines slipped while the texts were read, so that amounts moved to a neighbour.

<details>
<summary>Check your answer</summary>

**B.** Rounding up adds less than a tenth of a gram. Cedar does not notice that. For smoke oil in a small batch, a tenth is a large part of the whole. So the smaller an amount is, the more it grows in proportion.

Take 1.5 grams for 1,000. For 100 grams that is 0.15, and the sheet says 0.2. For 130 grams, calculated from that sheet, it is 0.26, and the sheet says 0.3. For 90 grams, calculated from this one, it is 0.21, and the sheet says 0.3 again. Then come 3,000 grams, and 10.0.

A person with a taste for smoke has no reason to raise vanilla and amber too, in the order of their size. Slipped lines would put the card's amounts in the wrong places, and 10.0 stands nowhere in the card's column.

</details>

The helper's log confirms it. In October it was given the formula for 1,000 grams, in January the one for 100, in March the one for 130, and on Friday the one for 90.

So the figure at the top lacks an arrow. A copy of every sheet went back into the archive, and the next request found it there. The line is a circle.

> **Good to know.** In the words of [post 07](ctx-007), the scan is a write, the search a select, the summary a compress and the helper an isolate. You looked at all four, and the fault came in through a fifth step, another write.

## 5. Who has a bottle

It is eleven o'clock. The batches of the other three sheets were mixed as well, and they were sold in the shop. The balance printed the same amounts of smoke oil as the sheets: 0.2 grams in October's 100, 0.3 in January's 130, and 0.3 in March's 90. The rule says at most 3 grams in 1,000.

> **Case question 5.** Which bottles have to come back today?
>
> - **A.** Those from March
> - **B.** Those from January and from March, because both batches got 0.3 grams
> - **C.** None, because in half a year nobody has complained

<details>
<summary>Check your answer</summary>

**A.** The rule is about a share, so divide: October has 2.0 grams in 1,000, January 2.3, and March 3.3. The same 0.3 grams stand in a smaller batch. The balance shows only tenths, so the true amounts may lie up to 0.05 higher or lower. Even then October and January stay below 3 grams.

For March the same uncertainty means that the batch may just have kept the rule. That is no reason to leave the bottles with people. C takes silence for a result, although nobody had asked.

</details>

March's batch filled three bottles. Two buyers get a second call before noon: please bring it back, and see a doctor if your skin has reacted. The third paid in cash and has only the notice, which now names the batch. One of the two says that it was the best bottle the house ever made.

Buyers from October and January learn that their bottle is smokier than it should be, and that they can exchange it. In the afternoon the perfumer compares all 26 sheets since September, for eleven perfumes, with the blue cards. Fifteen were calculated from another sheet. Apart from Night Ferry, none breaks a rule of the house, so the other buyers hear that they may use their bottles or exchange them. The fifteen batches stay off the shelf.

## 6. Plans for the next sheet

On Tuesday morning three plans lie on the table. This house keeps its papers for ninety years, so the plan should last.

> **Case question 6.** Which plan do you sign?
>
> - **A.** Round to the nearest tenth instead of always up, so that the errors cancel out.
> - **B.** If several texts name the same card, the search keeps the oldest one, because the card came first.
> - **C.** Sheets leave the search, and a program compares each new sheet with its card.

<details>
<summary>Check your answer</summary>

**C.** It cuts the circle where it closes. A sheet is still filed, as a record of what was mixed, in a folder that no search reads. Whatever error it contains, it is not read as a formula again. As [post 08](ctx-008) says, a result is worked out again and not remembered.

A treats this error and leaves the circle. You try it with the same four batches: smoke oil ends at 6.7 grams, still half as much again as the card says. And the next slip on a sheet would become a formula in the same way.

B gives the right answer today. But the perfumer sometimes improves a perfume and writes a new card, and then the old card would still win. A date says when a text was written. You need to know what kind of text it is, and that is one field, recorded when the text enters the archive ([post 10](ctx-010)). The house had it, as a colour.

</details>

By the evening the search finds only cards, each marked as a card. Two people have compared the scans for the eleven perfumes with the blue originals, and no other card may be used before that is done. When the perfumer writes a new card, the old one leaves the search the same hour. Until the new one has been scanned and compared, there is no sheet.

The program checks two things. No amount may lie a tenth of a gram or more away from the card's exact amount. And no ingredient may exceed its rule, even if the balance is wrong by 0.05. If either fails, no sheet is printed.

> **Find the mistake.** The colleague from Monday wants to simplify it: "Every sheet now starts from the card and lies less than a tenth of a gram above it. So the check against the 3 grams can go. It can never fire."

<details>
<summary>Show the mistake</summary>

Think of a customer who orders one bottle of 30 grams. By the card it needs 0.045 grams of smoke oil. Rounded up, it is 0.1, which is less than a tenth above the card. And 0.1 grams in 30 are 3.3 in 1,000, as much as in March, in one step and without any circle.

In a batch that is small enough, one rounding is too much. So the check stays, and Night Ferry is mixed in batches of at least 100 grams, or on a finer balance.

</details>

## 7. Wednesday, the same number

On Wednesday the perfumer writes: "Night Ferry, 3,000 grams, please, as on Friday." The program refuses to print: "Smoke oil: 10.0 on the sheet, 4.5 by card 47." You look into the archive, and no sheet is left in it. A search for Night Ferry brings the card and nothing else.

The perfumer's conversation has been open since Friday. The perfumer closes neither conversations nor drawers.

> **Case question 7.** Where does the 10.0 come from now?
>
> - **A.** From the helper, which remembers Friday's calculation
> - **B.** From the conversation, in which Friday's sheet still stands
> - **C.** From the index, which needs another night to forget the sheets

<details>
<summary>Check your answer</summary>

**B.** You cleaned the store, and the store feeds later searches. What an earlier search or answer has put into a window stays there until somebody takes it out ([post 07](ctx-007)). The assistant had the sheet before its eyes and did not search at all. A helper starts with a fresh window each time, so A falls. And you have just seen that the index finds only the card.

</details>

You start a new conversation, and the sheet says 4.5. But this one now contains a sheet as well. So from today the assistant gives the helper only the name and the weight, and the program adds the formula from the card.

## 8. The case is closed

<details>
<summary>Close the case</summary>

Since September a copy of every batch sheet had been filed in the archive that the assistant searches. In October the assistant read the card. After that it read the newest sheet each time, because the sheets looked like formulas and named the card as their source. Every sheet rounded up, so the small amounts grew from sheet to sheet. The search removed the card as a near copy, and nobody could see that the texts disagreed.

| Suspect | Verdict | What decided it |
|---|---|---|
| The bench | innocent | the printout says what the sheet says, and the bottle was the usual one |
| The scan | innocent | the formula was for 90 grams, and the scanned text equals the card |
| The summary | innocent | twenty repeats, with it and without it, gave the same message |
| The helper | calculated correctly | 0.3 for 90 grams makes 10.0 for 3,000, but its rounding gave the circle something to add up |
| The filing, on nobody's list | the cause | four sheets, each calculated from the paper before it |

**What you still do not know.** You do not know who has the third bottle from March, or whether it has harmed anybody. And you do not know what the scans of the other cards say. Nobody may use them until somebody has looked.

</details>

Before you doubt a model, ask which text it has read, and who wrote that text. If the answer is "the assistant itself", you have found a circle. Keep results for the record, and mark them, so that none comes back as a source.

## What to read next

- [Post 08 - Write strategies](ctx-008), if you did not miss the filing on the list of suspects. It asks what must stand beside everything that is saved.
- [Post 09 - Select strategies](ctx-009), if you wanted to buy a better reranker in question 3.
- [Post 14 - The system prompt as software](ctx-014) opens Part III, where a rule in a prompt is treated like code.
