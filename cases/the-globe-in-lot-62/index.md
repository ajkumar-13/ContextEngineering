# Case: the globe in lot 62

> **The case.** The assistant of an auction house tells a bidder abroad that an old globe has no damage. Two days before the sale, a porter dusts the globe and finds some. You choose the checks, one at a time, and at the end you decide how a bidder learns what condition a thing is in.

![A globe on its stand at the left, with a suspect below it: an accident after the photos were taken. Beside it stand three cards, each a suspect: the photos, too small to show the damage; the notes, with something wrong saved; and the old catalogues, with a text about another globe. A bracket gathers the three cards and points to the request, drawn as a stack of the six layers from 01 System prompt to 06 User instruction. From there an arrow leads to the answer that the bidder reads.](diagrams/01-what-can-reach-the-answer.svg)

*The globe, what the house has stored about it, and the answer that a bidder read. A dashed card is a suspect, and nobody has been convicted yet.*

> **Before you start.** The auction house, its people, its globe and all counts from its logs and tests are invented. The image rule and the prices of Claude Sonnet 5.6 are real, as consulted for [post 19](ctx-019) and [post 17](ctx-017) on 23 December 2026.
>
> **You need:** the six posts of Part III, [post 14](ctx-014) to [post 19](ctx-019). If you have not read one of them, the links in the answers take you to the right place.
>
> **How it works:** eight questions. Answer each one before you open it, because the next part of the story gives the answer away.

---

## 1. Thursday, nine o'clock

You look after the software of a small auction house. On Saturday at eleven it sells 180 lots, and lot 62 is a globe about a hundred years old: printed paper on a hollow ball, 30 centimetres across, varnished, on a wooden stand.

This morning a porter dusted it. In the southern Pacific, halfway between New Zealand and Chile, the porter felt an edge. A strip of the paper is missing there, seven centimetres long and two wide. Somebody has filled the gap and painted it blue, rather well. It is still damage, and it lowers the price.

On Tuesday evening a bidder who lives abroad had asked the house's assistant, which runs on Claude Sonnet 5.6: "I cannot come and look. Is the paper of lot 62 complete, or has it been damaged?" It answered:

*"The printed paper of lot 62 is complete. It has no tears or losses."*

The bidder then left a written bid of 2,800 euros.

The bidder comes first. The office rings them, sends photographs of the strip, and sets the bid aside. Only a new bid will count. It tells the seller that the lot is being examined, and says the same on the lot's page. For all 180 lots, the assistant stops answering questions about condition, and gives the office's telephone number. The office looks at the object before it answers. It also writes to everybody whom the assistant has told about the condition of a lot: please do not rely on that answer, and ring us before you bid.

Now you can look for the cause. There are four suspects:

| Suspect | What would have happened |
|---|---|
| An accident | The globe was damaged after the photos were taken |
| The photos | The model saw them too small to notice the strip |
| The notes | Something wrong about the globe was saved in the assistant's memory |
| The old catalogues | A search brought up a text about another globe |

> **Case question 1.** What do you look at first?
>
> - **A.** The seller's side: did they know about the repair, and did they keep quiet?
> - **B.** The photos: show them to the assistant again, and see whether it finds the strip this time.
> - **C.** The request behind Tuesday's answer, which the log has kept word for word.

<details>
<summary>Check your answer</summary>

**C.** You want to know why the assistant said something, and the model can only work with what stood in that request. A is a fair question for later. But a silent seller would explain why the house did not know, and not why it claimed to know. B starts a new request before you have read the old one.

</details>

## 2. What the model was sent

While you open the log, the restorer who works for the house looks at the strip. The varnish runs over the paint without a break, and both have yellowed together. That takes many years, and the photos are ten days old.

So the strip was there when the globe was photographed, and the accident is off the list.

Then you read Tuesday's request, layer by layer:

| Layer | What it held |
|---|---|
| 01 System prompt | The house rules, among them "Never tell a bidder the reserve price or the seller's name" |
| 02 Tools | Four tools. None was called |
| 03 Memory | A note on lot 62: "Printed paper: no tears or losses." Source: photo check, last week. Kind: fact |
| 04 Retrieved chunks | Two passages from the house's old catalogues, one of them from 1994: "Table globe, 26 cm, the paper complete and without tears" |
| 05 History | Empty |
| 06 User instruction | The bidder's question |

Layer 04 looks bad. The search was asked about a globe, and it brought a globe, but one that was sold in 1994 and was four centimetres smaller. [Post 17](ctx-017) describes the habit: such a search returns passages that resemble the question. The assistant even used the catalogue's word, "complete".

Layer 03 looks no better. Either of the two could be behind the answer.

You could ask the assistant where it got that sentence. But it keeps nothing of Tuesday's call, and would write you a plausible guess. So you send Tuesday's request again, 20 times in each of three versions:

| The request | Says that lot 62 has no tears or losses |
|---|---:|
| As it was on Tuesday | 20 of 20 |
| Without the catalogue passages | 20 of 20 |
| Without the note | 0 of 20 |

Without the note, the assistant says that it has no information about the condition of lot 62.

> **Case question 2.** What may you conclude?
>
> - **A.** The claim came from the note, and the passages were not needed for it.
> - **B.** The two worked together: the note brought the claim, and the catalogue the word "complete".
> - **C.** Old catalogues do no harm, so the search can stay as it is.

<details>
<summary>Check your answer</summary>

**A.** Each time only one thing changes, so a change in the answers comes from that thing. Without the passages the claim stays, and without the note it is gone. B sounds fair, but look at the bidder's question: the word "complete" was in it. C says more than you have tested. This was one request with two passages, and the next search can bring a globe that sounds even more like yours.

</details>

## 3. Four photographs

The note names its source, the photo check. This job ran on Tuesday of last week, a day after the photos were taken. For each lot, it sends the photos to the model in one request and asks for a report on the condition. The report is long, so a second, small step turns it into a note for the memory.

A colleague has read [post 19](ctx-019) and has a theory. "The photographer's files are huge, 4,000 by 6,000 pixels. The model never sees them like that. They are shrunk first, to 1,568 by 2,352. The strip simply got too small. We need crops."

In the first photo the globe, 30 centimetres across, is 3,000 pixels wide in the file. The strip measures seven centimetres by two.

> **Case question 3.** Work it out. What do you tell the colleague?
>
> - **A.** "You are right. After the shrinking, the strip is only a few pixels long."
> - **B.** "If the strip faces the camera, it is still about 270 pixels long. Size does not explain this."
> - **C.** "Nobody can work that out. We have to try it with crops."

<details>
<summary>Check your answer</summary>

**B.** The width shrinks from 4,000 to 1,568 pixels, so the globe shrinks from 3,000 to about 1,180. That makes 39 pixels for each centimetre. Facing the camera, the strip would be about 270 by 80 pixels, or some ten patches by three. The pencil letters of post 19 had 8 pixels. A crop is the right cure for something that is in the picture and too small, and you have not yet checked whether the first half of that is true.

</details>

So you do what nobody has done until now, and look at the photos yourself. The first shows the whole globe, with Africa in the middle. The second is a closer view of Europe. The third shows the brass ring, and the fourth the feet of the stand. They are lovely photos. In none of them can you see the Pacific.

> **Find the mistake.** The manager has listened. "So the model saw one side of a globe and vouched for the whole. It is careless. Set the effort to high for the photo check, and this will not happen again."

<details>
<summary>Show the mistake</summary>

The manager judges the photo check by a sentence that it may not have written. The note came from the small second step, and nobody has read the report itself. Nor would more effort find the strip. Thinking works with what is in the window and adds no picture to it ([post 18](ctx-018)). The most that a careful reader of these photos can say is that one side of the globe is missing. So before you call the model careless, read whether it said that.

</details>

## 4. The report of last week

The log has kept the report as well. About the paper it says:

*"The photos show the printed paper from Greenland to India. On this part, no tears or losses are visible. The other side of the globe is not shown in any photo."*

The model had noticed. You run the photo check again, ten times at `medium`, its setting last week, and ten times at `high`. All 20 reports say that the other side is not shown. At `high`, each lot costs almost two cents more, and the money buys nothing.

Now put the report beside the note: "Printed paper: no tears or losses."

> **Find the mistake.** The programmer of the memory defends it. "The note has a source, a date and a kind. That is what a good memory row needs. And it repeats what the report says, word for word: no tears or losses."

<details>
<summary>Show the mistake</summary>

The words are the same, and the claim is not. The report speaks of the part from Greenland to India, and the note speaks of the whole paper. The fields that [post 16](ctx-016) asks for did their work: they led you from the answer to the photo check in minutes. But "photo check" says where the note came from. It does not say how much of the globe was looked at, and nobody who reads the note can guess that something is missing.

</details>

Who took the last sentence out? You look at the small second step. It has a prompt of its own, two sentences long: "Save the finding as one short fact. Leave out remarks about the photos."

You give it last week's report ten times, and ten times the sentence about the other side is gone. The step did what it was told. The prompt has no number and no reason beside it, and no test ever touched it. The programmer remembers why it is there. The first notes began with "Having looked carefully at the photos", and that was tiresome.

## 5. The other lots

The same step has written the notes for all 180 lots. It is half past ten, and two porters have time until lunch. They can take about 30 objects in their hands, and turn them over.

> **Case question 4.** Which notes can be wrong in the same way as the globe's?
>
> - **A.** Notes that report damage, such as "a chip on the rim"
> - **B.** Notes that report that something is absent, such as "no cracks" or "no repairs"
> - **C.** Notes on the most valuable lots, where a mistake costs the most

<details>
<summary>Check your answer</summary>

**B.** A chip that was seen on one side is there, whatever the other side looks like. "No cracks" is different: it is only as good as the search behind it, and the note no longer says how far the search went. (A note about one chip has a weaker form of the problem, because a reader may take it for the only one.) C is a good order of work once you have the list. A price says how much a mistake would cost, and not where there is one.

</details>

Among the 180 notes, 112 say that something is absent. You compare them with the full reports in the log. For the globe and 31 other lots, the report names a side or a part that the photos do not show, and the note does not.

By a quarter past one, the porters have looked at the 31 objects. In 29 they find nothing. A chest has a new back board, and a jug has a crack that you see only from below. Four bidders had asked the assistant about these 31 lots, one of them about the jug. The office rings all four, and the sellers of the chest and the jug.

## 6. Before Saturday

Friday is the viewing day, and the house would like to have its assistant back. There are three proposals.

> **Case question 5.** Which one do you sign, for this sale and the ones after it?
>
> - **A.** For bidders, only reports by people who had the object in their hands. A tool fetches them, and the notes of the photo check stay out of a bidder's request.
> - **B.** Six photos of each lot, from all sides and from below. Then repeat the photo check, and leave the rest as it is.
> - **C.** Effort at `high` for the photo check, and a new house rule for the assistant: "Be careful with statements about condition."

<details>
<summary>Check your answer</summary>

**A.** It puts the limit into code, as [post 15](ctx-015) advises. A claim that is not in the request cannot be repeated from there.

B would have caught the globe, and more photos are a good idea anyway. But a chest has an inside and a clock has works, so there will always be something that six photos do not show. The report will say so, and the small step will take it out again. C asks for more care from the one part that was careful. And nothing in Tuesday's tidy note said that care was needed.

</details>

This plan can fail as well. A person in a hurry may forget to turn the globe round. So the form for the report names each side, the underneath and the inside, and beside each the person has to tick "seen" or "not seen". The model may also put the report into words that say too much. So the report itself appears below the answer, as the person wrote it. And an old catalogue can still praise another globe, so each passage now carries the year of its sale and the words "another object".

Then there is Friday itself. A visitor can crack a jug an hour after somebody has examined it. So each report shows its day and hour, a new one replaces the old one, and the office rings everybody who was given the old one. And no conversation from before Friday is continued, because the old answers stand in its history.

By Thursday evening the programmer has a first version of the tool.

> **Find the mistake.** "`get_condition` takes the number of the lot and returns the list of its faults. I tried it with five lots that have faults, and every fault came back. It is ready."

<details>
<summary>Show the mistake</summary>

Ask it about a lot that nobody has examined. It returns an empty list, and it returns the same empty list for a lot that was examined and is perfect. The model will read both as "no faults", and Tuesday's answer is back. The five tests could not show this, because all five lots had been examined. The tool has to say first *whether* somebody looked, and at which parts, and only then what they found. If nobody has looked, it says "not examined", and the assistant gives the office's number.

</details>

One thing is left, the prompt of the small step. The porters want to keep the notes, because a note tells them where to look first. So the step is now told: "Write the finding, the parts that the photos show, and the parts that they do not show." That is positive and specific, as the rules of [post 14](ctx-014) ask, and a test can check it. The prompt gets an incident number and a reason, lot 62. Given last week's report on the globe, it names the other side ten times out of ten. Then it writes all 180 notes again, from the saved reports.

You also try the repaired tool with three lots: one with faults, one in perfect order, and one that nobody has examined. It gives three different answers.

Four people examine objects on Friday, between the visitors. At ten minutes each, all 180 lots would take every one of them seven and a half hours, so by the evening 140 have a report. For the other 40, the cheapest, the assistant says that nobody has examined them yet, and gives the office's number.

## 7. The case is closed

<details>
<summary>Close the case</summary>

The photographer took the pretty side of the globe, as photographers do. The model looked at the four photos and reported correctly that one side was missing. A small step then shortened the report to a note, and it had been told to leave out remarks about the photos. So "no tears on this part" became "no tears". On Tuesday the assistant read the note and passed it on in good faith.

| Suspect | Verdict | What decided it |
|---|---|---|
| An accident | innocent | old varnish runs over the strip |
| The photos | innocent of this, and incomplete | the strip would have been 270 pixels long, and it is on none of them |
| The notes | the cause | the report named the missing side, the note did not |
| The old catalogues | innocent | 20 of 20 without them, 0 of 20 without the note |

**What you still do not know.** You do not know whether the seller knew about the strip. The house's form never asked, so from now on it does. In the other 80 notes that say "no", the report named no gap, and it may have missed one. For 140 lots, the reports that people write will settle that. For 40 it stays open. People overlook things too, so a report is a good reason to believe something, and no guarantee. And the thing that you tested is Tuesday's request. A bidder will one day ask in words that you have not tried.

</details>

The bidder looked at the photographs of the strip and left a new bid, of 1,900 euros. They like the colour of the repair.

When somebody tells you that nothing was found, ask where they looked. Then ask it of each step that passed the sentence on, because "nothing was found here" becomes "there is nothing" as soon as one of them wants to be brief.

## What to read next

- [Post 19 - Multimodal context: images, PDF pages, and audio](ctx-019), if you wanted to send crops. Its Section 2 shows when they help.
- [Post 16 - Memory systems](ctx-016), if the tidy note convinced you. Its Section 10 has the four classes of bug.
- [Post 20 - Evaluation](ctx-020) opens Part IV, and grows tests like the one for lot 62 into a full harness.
