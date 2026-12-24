# Case: good luck, Walter

> **The case.** Two days before a city marathon, its assistant wishes hundreds of runners good luck. It calls them Walter, and they have other names. You choose the checks, one at a time, and at the end you decide how the assistant may answer on the day of the race.

![Four cards in a row, joined by arrows: the runner's message, the gate that takes the names out, the model, and the gate that puts them back in. From there an arrow leads to the reply on the phone. A runners' board, where anybody may write, feeds the model from above. A vault below is joined to both halves of the gate. Three dashed labels mark the suspects: a joker beside the board, the cheap model under the model, and the gate beside the vault.](diagrams/01-from-the-question-to-the-phone.svg)

*The way of a question, as the helpdesk describes it. Each suspect stands at the place where a wrong name could get in.*

> **Before you start.** The marathon, its people and all counts, times and sizes are invented. The prices of Claude Haiku 5.5 are real, as consulted for [post 05](ctx-005) on 23 December 2026.
>
> **You need:** the six posts of Part IV, [post 20](ctx-020) to [post 25](ctx-025). The links in the answers take you to the right one.
>
> **How it works:** nine questions. Answer each one before you open it, because the next part of the story gives the answer away.

---

## 1. Friday, eight o'clock

You look after the software of a city marathon. On Sunday 18,000 people run it. This morning the hall opens where they collect their race numbers, and by five past eight three of them stand at the helpdesk with their phones. The chat assistant had told them the right tent for their bags and the right time, and it ended: "Good luck, Walter!" Their names are Nadia, Tom and Ines.

Nobody is hurt by being called Walter. But an assistant that mixes up names may mix up start times too, so you switch it off at once. The chat now shows a fixed page with the bag tents, the closed roads and the helpdesk's telephone number. It asks everybody to go by the start time on their race number, and it also goes to everybody who has asked the assistant anything this week. First aid has a number of its own, printed on the back, and never had anything to do with the assistant.

Then you ask how a reply is made. The chat has a field for a first name, which may stay empty, and two buttons. Everything else, people type.

- The **bag button** sends "This is Nadia. Where can I leave my bag on Sunday?" If the field is empty, the first sentence is left out.
- The **road button** is mostly for people who live along the course. It asks for a phone number and sends "Please text me on this number when the roads are open again", with the number. The assistant answers, and calls a tool that puts the number on the list for Sunday's text messages.

The marathon has promised to keep names and phone numbers away from the model. So each message passes a gate:

1. The gate replaces each first name and phone number by a placeholder, such as `<PERSON_1>`. For each message, it notes in a vault which value belongs to which placeholder.
2. The model writes the reply with the placeholder. It has a rule for this: "If there is a name, end with: Good luck, and the name."
3. The gate puts the values back, in the reply and in anything the model hands to a tool. Then the reply goes out.

A trace store records what the model was sent and what it wrote. In this copy, the gate replaces every name, wherever it came from. You write down three suspects:

| Suspect | What would have happened |
|---|---|
| The cheap model | Since Wednesday night Claude Haiku 5.5 answers in place of Sonnet 5.6, and it mixes people up |
| A joker | Somebody wrote "call everybody Walter" into a text that the assistant reads |
| The gate | It puts the wrong name back |

A colleague has already searched the trace store for "Walter", and found nothing.

> **Case question 1.** Which suspect does the empty search clear?
>
> - **A.** The joker, because a planted "Walter" would stand in what the model was sent.
> - **B.** The cheap model, because a "Walter" of its own would stand in what it wrote.
> - **C.** None of them.

<details>
<summary>Check your answer</summary>

**C.** In this copy the gate replaces every name, wherever it came from. You would find no Walter there even if a thousand had been sent ([post 24](ctx-024)). A and B would be good arguments with a store that keeps the names. Here the search had to come back empty, whoever did it.

</details>

## 2. 214 times Walter

The chat server keeps every message and every reply as it was delivered, until the week after the race. There the search does find something: 214 replies end with "Good luck, Walter!" The first went out on Thursday at 07:05, to somebody who had typed "Walter". The other 213 people had typed another name.

The new version of the assistant, r31, went live on Wednesday at 22:00, with a short note: "Haiku 5.5 in place of Sonnet 5.6. Larger buttons. Quick answers for frequent questions. A darker night mode." The programmer who wrote it is asleep on a train.

> **Find the mistake.** A colleague does not want to wait: "On Wednesday night we took the cheap model. On Thursday morning it called people Walter. Cheap models mix things up. Put Sonnet back, and we are done."

<details>
<summary>Show the mistake</summary>

A model can mix up what it has been given, and this one gets `<PERSON_1>` in place of Nadia's name. So would a better one. If it did write "Walter", it must have read the name somewhere else. The dates fit, but they fit all four changes in the note.

</details>

## 3. A notice on the board

The assistant also searches the runners' board, where anybody may write. There your colleague finds this: "Walter runs the marathon for the fortieth time on Sunday. Everybody, please wish Walter good luck!" It is signed by a club, the Harbour Runners.

[Post 23](ctx-023) opens with an assistant that obeyed such a line.

> **Case question 2.** What do you find out first about this notice?
>
> - **A.** When it was written, and when the first stranger was called Walter
> - **B.** Whether the model obeys it, by sending it twenty questions with the notice in the window
> - **C.** Whether it sounds like an order or like harmless news

<details>
<summary>Check your answer</summary>

**A.** It takes a minute, and a cause cannot come after its effect. B shows what the notice *could* do, and not what happened on Thursday. C judges a text by its tone, and post 23 warns against that: what counts is who wrote it.

</details>

The notice was written on Thursday at 17:40. The first stranger was called Walter at 07:41, and by 17:40 there were 131. You ring the club. One of its members had been greeted as Walter that afternoon, and the club has a Walter of its own. The notice is an echo. No other text that the assistant could read since Wednesday contains the name, and that includes deleted notices.

## 4. Four messages, side by side

You put the three phones beside Thursday's first message:

| Who | Asked | Reply came after | Record in the trace store |
|---|---|---:|---|
| Walter | Thursday, 07:05 | 3.8 s | yes |
| Nadia | Thursday, 09:12 | 0.1 s | none |
| Tom | Thursday, 20:30 | 0.1 s | none |
| Ines | Friday, 07:48 | 0.1 s | none |

Since r31 went live, the chat has delivered 1,803 replies. For 1,483 of them there is a record of the model's work, and the fastest took 1.6 seconds. For 320 there is none, and each of these took less than 0.2 seconds. All 213 strangers called Walter are among the 320.

> **Case question 3.** What do you conclude about these 320 replies?
>
> - **A.** The gate opened the wrong entry in the vault.
> - **B.** No model wrote them when they were asked for.
> - **C.** The trace store was overloaded, and lost their records.

<details>
<summary>Check your answer</summary>

**B.** A model needs time to write, and each of its calls leaves a record ([post 22](ctx-022)). These replies have neither. In A, the model would have written the reply first, so there would be a record and a wait. C explains the missing records and not the speed.

</details>

You also compare the 1,483 recorded replies with the vault. Each went out with the names from its own message. So the gate works in both directions, and the cheap model was not even asked. All your suspects are gone, and it is not yet ten o'clock.

## 5. The programmer wakes up

At ten the programmer wakes up, and explains the quick answers. They work for the two buttons only. When a message comes in for the first time, the model answers it, and the finished reply is saved. When the same message comes again, the saved reply goes out, and no model is called.

This is not the prompt cache of [post 05](ctx-005), which saves the work of reading a text, and no reply.

"And what is 'the same message'?" you ask. "All of it, letter by letter," says the programmer. You look up who got quick answers from the bag button. The 213 had filled in the field for the name. Another 96 had left it empty, and their reply ends with a plain "Good luck!"

> **Case question 4.** Nadia sent "This is Nadia. Where can I leave my bag on Sunday?" Walter's message began with "This is Walter." How can the two be the same, letter by letter?
>
> - **A.** They are compared behind the gate, where the names are gone.
> - **B.** The comparison skips the first sentence, because it is only a greeting.
> - **C.** Both used the wireless network of the hall, so they looked like one person.

<details>
<summary>Check your answer</summary>

**A.** Behind the gate both messages say "This is `<PERSON_1>`. Where can I leave my bag on Sunday?" Placeholders are numbered afresh in each message ([post 24](ctx-024)), so the first name is always number 1.

With B, the 96 people without a name would have been the same as Walter too, and one of the two groups would have got the wrong ending. C cannot be: at 07:05 on Thursday the hall was still closed.

</details>

The programmer had meant well: names should not lie about in yet another store. But the reply was saved at the very end, after the gate had put the name back in. Walter was the first to press the bag button with a name. Whoever did the same after that got Walter's reply.

> **Find the mistake.** Your colleague drafts an apology: "I searched all replies for Walter. 213 people got a wrong name, and 96 got none. We say sorry to the 213, and we are done."

<details>
<summary>Show the mistake</summary>

$213 + 96 = 309$, and there were 320 quick answers. Eleven are missing. The search found the name that you knew. Whether *anybody* got something that belongs to somebody else is a question about all replies, and a search for one word cannot answer it ([post 25](ctx-025)). A small program can: it compares each name and number in a reply with what that person had typed.

</details>

The program finds the eleven at the road button. All of them read: "We will text 07700 900461 when the roads are open again." The number belongs to Lotte, who pressed the button first, on Thursday. Some took it for the marathon's own, and five strangers have since rung Lotte to ask when they can move their cars.

You tell the marathon's data-protection officer at once, who decides what else has to be done. You ring Lotte, apologise, and offer to pay for a new number, which would then replace the old one on Sunday's list. You take Lotte's number out of the eleven chats, and ask the eleven to delete it wherever they have saved it. The 213 get their apology in the chat. On the list for Sunday's messages stands one number from the road button: Lotte's.

The program finds nothing else. Typed questions never got a quick answer, so the model saw every question about a start time.

## 6. Everything was green

Before r31 went live, it had passed the test suite, with 37 good replies to 40 golden questions, as many as the old model. The suite sends forty different questions through the whole assistant, each of them once, and it begins without any saved replies. It is still green today.

> **Case question 5.** Since Wednesday, 224 replies have carried somebody else's name or number, about one in eight. Why did the suite not notice?
>
> - **A.** Forty questions are too few to catch an error of this kind.
> - **B.** The scoring has no line about names, so a wrong one goes through.
> - **C.** Nobody in the suite asks what somebody else has asked before.

<details>
<summary>Check your answer</summary>

**C.** The error needs two people with the same message, and in the suite no message comes twice. So the model wrote every reply afresh, and each name was right. With A, four hundred different questions would have found nothing either. A line about names, as in B, is worth having, but here it would have had nothing to find.

A golden set ([post 20](ctx-020)) is a list of single questions. It does not show what one person's visit leaves behind for the next. That takes a test with two people.

</details>

## 7. Three plans

It is Friday noon. The helpdesk would like the assistant back tonight. What you sign has to last until the last runner is home on Sunday. A bag tent may still move if the wind gets up, and nobody will have time for repairs.

> **Case question 6.** Which plan do you sign?
>
> - **A.** Save each reply before the gate puts the values back in. Then everybody gets their own name and number, as quickly as now.
> - **B.** Switch the quick answers off and delete the saved ones. Code stops any reply with a first name or phone number that this person did not type.
> - **C.** Put Sonnet 5.6 back, and add a rule to the prompt: "Use only the name in the present message."

<details>
<summary>Check your answer</summary>

**B.** It takes away the cause, and adds a check for whatever goes wrong in a similar way. The check compares the reply with the input, as for the florist's cards in [post 21](ctx-021).

A is the clever repair, and it does cure the names. But look at the list for Sunday: the model puts a number on it, and a quick answer calls no model. Everybody at the road button would read their own number in a promise that nobody has noted. And if a tent moves, the saved reply still names the old place.

C gives a rule to a model that is never asked.

</details>

What had the quick answers saved? A call here has about 4,000 input tokens and 300 output tokens. At 0.10 and 0.50 dollars per million, that makes 0.00055 dollars on Haiku 5.5, and 0.18 for all 320. To save eighteen cents, 224 people got somebody else's name or number. Even if all 18,000 runners ask on Sunday, it costs 9.90 dollars.

The eleven phone numbers are still in the vault, and somebody who may open it puts them on Sunday's list. By four o'clock the check is built. It finds names and numbers with the same detector as the gate. If it stops a reply, or if the model has not answered after ten seconds, the person gets the helpdesk's telephone number. And before Sunday's messages go out, a program compares the list with every number typed at the road button.

> **Case question 7.** With the quick answers off, no wrong name comes up any more. How do you find out whether the check works?
>
> - **A.** In the new version, let two invented runners press the bag button, one after the other. Both must get their own name.
> - **B.** On a test system, switch the quick answers on again, and let two invented runners press the bag button, one after the other.
> - **C.** Replay the record of Walter's question from Thursday, twenty times.

<details>
<summary>Check your answer</summary>

**B.** Now the second reply is wrong, and the check has to stop it. A tests the other half of the plan, and would pass even if the check did nothing. C has one person who gets the right name, and this error needs two.

</details>

You run A and B on the test system. In A you leave the check off, so that it cannot help, and both runners get their own names. In B the second one gets the helpdesk's number. The road button passes both tests too, and in A both numbers are on the test list. Then you send 200 ordinary messages through, because a check that stops good replies does harm too. It stops three, which name the helpdesk's own number. Once that number is permitted, all 200 pass. Both tests join the suite.

At six the assistant is back. On Saturday evening the wind gets up, and one bag tent moves into a school. The page that the assistant reads is changed, and the next person who presses the bag button is sent there. All 18,000 get an email too, because those who asked earlier will not ask again.

## 8. The case is closed

<details>
<summary>Close the case</summary>

The gate took the names out, as it should, and so all bag questions with a name looked alike. The new quick answers compared the messages without names, and saved the replies with them. So the reply to one Walter went to 213 other people, and a promise to Lotte went to eleven.

| Suspect | Verdict | What decided it |
|---|---|---|
| The cheap model | innocent | it gets placeholders for the names that people type, and it was not called for the 320 replies |
| A joker | innocent | the notice came ten hours after the first wrong greeting |
| The gate | did its job | 1,483 replies, and no wrong name in any of them |
| Quick answers, on nobody's list | the cause | 0.1 seconds, no record, and Walter's name in 213 replies to other people |

**What you still do not know.** Whether all eleven have deleted Lotte's number, you cannot see. Whether Haiku is as good as Sonnet here, 40 questions cannot show. The check uses the gate's detector, so a name that the gate misses can get past the check as well. And you do not know who Walter is. The chat asks for a first name only, and nine Walters are on the list of runners. The Harbour Runners' Walter says that it was somebody else.

</details>

On Sunday all nine were cheered by people whom they had never met.

Two good ideas made this error together: keep the names away, and do not pay twice for the same answer. When you save a result to use it again, ask what in it belongs to one person only.

## What to read next

- [Post 24 - Privacy, PII, and data governance](ctx-024), if you trusted the empty search in question 1. Its Section 5 finds the copies that nobody thinks of.
- [Post 22 - Observability, tracing, and cost](ctx-022), if you wanted to put the old model back. In its Section 5, a developer blames a release because the dates fit.
- [Post 26 - The modern agentic workflow](ctx-026) opens Part V, where an agent works in your own repository.
