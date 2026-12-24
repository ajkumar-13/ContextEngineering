# Case: the bull in the Long Meadow

> **The case.** A balloon company has an assistant that tells its guests where to meet. One Saturday it sends a birthday party to a field that the company has not used for months, and that has a new tenant. You choose the checks, one at a time, and at the end you decide what the assistant may tell the guests on Sunday.

![Five cards in a row, joined by arrows: the sheet, the export, the request with its six layers, the model, and the answer. Under the first four stands a suspect each: the sheet, with a wrong field written down; the update, with a new export since Thursday; the cache, with text from the spring; and the model, which made the field up.](diagrams/01-from-the-sheet-to-the-guests.svg)

*The way from the morning's sheet to a guest's phone. Each suspect stands at the step where it could spoil the answer.*

> **Before you start.** The company, its people, its bull and all the counts from its logs and tests are invented. We chose the token counts to be about the size of those in the posts. The window, prices and cache rules of Claude Sonnet 5.6 are real, as consulted for [post 04](ctx-004) and [post 05](ctx-005) on 23 December 2026.
>
> **You need:** [post 02](ctx-002) to [post 06](ctx-006). If you have not read one of them, the links in the answers take you to the right place.
>
> **How it works:** nine questions. Answer each one before you open it, because the next part of the story gives the answer away.

---

## 1. Saturday, ten past six

You look after the software of a company that flies hot-air balloons. The wind decides each morning which field a balloon starts from. At five o'clock the flight leader writes the day's sheet, with one entry for each balloon: time, pilot, crew, field, and then a list of vehicles, equipment, contacts and notes. An assistant on Claude Sonnet 5.6 reads the sheet and answers questions on the phone.

Today five balloons fly. On the sheet they stand in this order: Buzzard, Finch, Heron, Kestrel, Magpie.

At ten past six, the Magpie waits in the orchard with its crew and without its guests. They are a party of twelve, here for a seventieth birthday, and they stand at the gate of the Long Meadow, six kilometres away. The company stopped using that field in May, when the farmer put a bull on it. The bull is asleep. That is the only good luck in this story.

The guests come first. The office asks the twelve to stay on the road side of the gate, and sends a van. You switch off the assistant's answers about today, so that everybody who asks gets the office's telephone number. The office rings all the other parties and crews of the morning. The pilots are safe from this: they have their own weather report, and never take a decision from the assistant.

Then you read what the assistant wrote at 05:24:

*"You fly with the Magpie today. Please meet us at 06:10 at the Long Meadow."*

You put four suspects on a sheet of paper:

| Suspect | What would have happened |
|---|---|
| The sheet | The flight leader wrote down the wrong field |
| The update | Since Thursday, a new program has exported the sheet for the assistant, and it spoils something |
| The cache | It handed out a text from the spring, when the Long Meadow was still in use |
| The model | It made the field up |

> **Case question 1.** You have a quarter of an hour. What do you do first?
>
> - **A.** Put the same question to a stronger model and see whether it does better.
> - **B.** Clear the prompt cache, in case it holds an old text.
> - **C.** List every answer of this morning that names a field, and compare each with the sheet.

<details>
<summary>Check your answer</summary>

**C.** The office is already ringing the others, so you can look for the cause. This check tells the suspects apart, because a wrong sheet, a bad export and a weak model leave different patterns. A and B change something before you know what is broken. If the next answer is right, you will not know why.

</details>

## 2. Thirty-one answers

The flight leader's sheet hangs on the wall. It says: Magpie, 06:10, orchard. The file behind it was last saved at 05:02, and nobody has touched it since. You go through the log with this sheet beside you:

| Who asked | About | Answers | Wrong field |
|---|---|---:|---:|
| Crews | all five balloons | 9 | 0 |
| Guests | the first four balloons | 19 | 0 |
| Guests | the Magpie | 3 | 3 |

So the sheet was right when it was written. The Magpie's own crew asked at 05:15 and was sent to the orchard. Nine minutes later the first of its guests asked, and was sent to the bull.

> **Find the mistake.** The manager looks over your shoulder: "Three wrong out of 31. Every model gets one answer in ten wrong. Let's buy the better one, and the problem is gone."

<details>
<summary>Show the mistake</summary>

The manager counts the errors and does not look where they are. If the model slipped now and then, you would expect the errors to be scattered over the balloons, with different wrong fields. Here all three concern one balloon, all three come from guests, and all three name the same field. That is a pattern, and a pattern has a cause. You do not know yet whether the model is part of it.

</details>

What is different when a guest asks? You look at how the two requests are built. Crew members sign in, so the application knows their balloon and sends that entry alone. Guests do not sign in, so the application sends them the whole sheet. It is always the sheet of today, and never an older one.

## 3. "It is the cache"

You would now like to read the request of 05:24. You cannot. Guests sometimes write about their health, so the log keeps the answers and deletes the text of the requests. For each request it keeps the size of each layer, for thirty days. This is what is left of two calls:

| Tokens | The crew, 05:15 | The guest, 05:24 |
|---|---:|---:|
| 01 and 02, rules and tools, read from the cache | 2,400 | 2,400 |
| 04, today's sheet | 439 | 1,800 |
| 06, the question | 12 | 21 |

"There you are," says a colleague. "It read 2,400 tokens from the cache. In spring we met at the Long Meadow every other day, and the cache still has it. Change one word of the greeting in the rules, so that a fresh copy is written, and it will forget that field."

> **Case question 2.** Suppose you had done that at 05:23, and nothing else. What would the guest of the Magpie have heard at 05:24?
>
> - **A.** The right field, because the old text is gone.
> - **B.** The Long Meadow, and the call would have cost about half a cent more.
> - **C.** The right field, and later callers the Long Meadow again, once the new copy is a few minutes old.

<details>
<summary>Check your answer</summary>

**B.** The cache stores the work of reading a text, and not another version of the text. A hit needs a beginning that is identical, to the letter, to the one that the application is sending now. So the model reads what your application sends, with a cache or without one. An entry also lives only five minutes after its last use, so nothing in it is left from the spring.

What changes is the bill. That call would have written 2,400 tokens for 0.0060 dollars, where it read them for 0.00024. [Post 03](ctx-003) shows why an identical beginning can be reused, and [post 05](ctx-005) has the prices.

</details>

Still, the colleague's remark is worth something. If the cached part mentions the Long Meadow, then your application has sent it this very morning. The rules are a file, so you search the file, and there it is, in a line from March:

*"The meeting point is the Long Meadow, unless today's sheet names another field for the balloon."*

In March that was sensible. When the bull came, nobody thought of this line, and nothing reminded them, because the sheet names a field for every balloon, every day. Apart from this line, the rules name no field, and they contain no times.

The office rings the guest of 05:24, who reads the question from the phone: "We fly with the Magpie today. When and where do we meet?"

> **Case question 3.** The same line stood in all 31 requests. Look again at the answer of 05:24. On today's sheet, only the Magpie meets at 06:10. What do you now believe?
>
> - **A.** The model had at least a part of today's entry for the Magpie, and it found no field there.
> - **B.** The rule and the sheet contradicted each other, and the model did not know which of them wins.
> - **C.** The model read nothing about the Magpie, and filled in the whole answer from the rules.

<details>
<summary>Check your answer</summary>

**A.** The time is right. The guest did not mention it and the rules contain none, so it came from today's entry. The place comes from the rule for the case that the sheet names no field. So the model behaved as if the entry had a time and no field.

B sounds like the conflict of [post 06](ctx-006). But this rule already says who wins, and in 28 answers the sheet won. C cannot explain the 06:10.

</details>

The model did not make the field up. We told it to say this. But the flight leader's sheet has a field for the Magpie, so there are two possibilities left. Either the field never reached the model, or it was there and the model overlooked it.

## 4. What the sizes say

The texts are deleted, but you have thirty days of sizes. The new export went live on Wednesday night. You pick five mornings and note how large the sheet was in the guests' requests. It has the same size in every guest's request of one morning.

| Morning | Balloons | The sheet, tokens |
|---|---:|---:|
| Saturday a week ago | 5 | 1,046 |
| Wednesday | 3 | 633 |
| Thursday, new export | 3 | 1,330 |
| Friday | 4 | 1,752 |
| Today | 5 | 1,800 |

The programmer explains the jump on Thursday. The office has a new weather display, which needs the sheet as indented JSON, a format for programs with a label at every value. So the new export writes JSON, for the display and for the assistant. The content is the same. [Post 04](ctx-004) measured such a jump with OpenAI's encodings: one support ticket took 87 tokens as prose and 183 as indented JSON.

> **Case question 4.** What do these numbers tell you about today?
>
> - **A.** The context window was full, so there was no room for the rest of the sheet.
> - **B.** The sheet has become so long that the Magpie's field was lost in the middle.
> - **C.** Today's sheet is too small. A part of it seems to be missing.

<details>
<summary>Check your answer</summary>

**C.** In the new form an entry takes about 440 tokens: 1,330 for three balloons, 1,752 for four. Five balloons should need about 2,200, and only 1,800 arrived. That is a strong hint and not yet a proof. The Magpie's own entry has its usual size, as the crew's request shows, but the other four could be shorter today.

A is the popular guess. The whole request had 4,221 tokens, and the window of this model holds a million. A request that is too long also comes back with an error, as post 04 says, and here nobody saw one. B is hard to believe in a request this short, and the Magpie does not stand in the middle. It is the last entry.

</details>

The doubt can be removed. The text of 05:24 is gone, but the sheet and the program are still there. You let the program build a guest's request from today's sheet once more, and this time you print it. The sheet in it has 1,800 tokens, and it breaks off inside the last entry. There is the name Magpie, the time 06:10, the pilot, and a crew list that ends in the middle of a name: "T. Lund, J. Ba". After that comes the guest's question. The field would have stood two lines further down.

Now you search the program for the number 1,800, and find it. In spring somebody gave the sheet a limit, so that no layer can grow without notice. That is good practice, and post 04 recommends it. An entry took about 210 tokens then, so even the whole fleet of eight balloons would have fitted. But when a sheet is longer than the limit, the program cuts off the end, and it tells nobody.

You also want to know what a model does with such a request. So you send both versions 20 times each, to the present model and to a stronger one:

| The guest's request | Present model | Stronger model |
|---|---|---|
| Cut at 1,800 tokens | 20 times the Long Meadow | 16 times the Long Meadow, 4 times "please ask the office" |
| The whole sheet, 2,196 tokens | 20 times the orchard | 20 times the orchard |

Without the whole sheet, the stronger model sometimes notices the gap, but it cannot name the orchard either.

> **Find the mistake.** The programmer objects: "The new export has run since Thursday. Thursday was fine, Friday was fine, seven balloons and not one complaint. And the limit has been there since spring. So it is neither of the two."

<details>
<summary>Show the mistake</summary>

Each of the two is harmless alone, and that is exactly why nobody saw them. In the old form, five balloons took 1,046 tokens, far below the limit. In the new form, three took 1,330 and four took 1,752, just 48 tokens below it. Today was the first morning with the new form *and* five balloons.

</details>

## 5. Three plans

It is Saturday noon. Tomorrow the whole fleet flies, all eight balloons, and the office would like to have the assistant back. The old export still exists, and the weather display can go on using the new one. Three plans are on the table. Whatever you sign will stay in place, because nobody has time to come back to it this season.

> **Case question 5.** Which one do you sign for the rest of the season?
>
> - **A.** Take the limit out, and leave the rest as it is. Eight balloons in the new form need about 3,500 tokens, and the window holds a million.
> - **B.** Give the assistant plain text again, with a limit of 3,000 tokens. Refuse, and never cut, a sheet that is too long or has an entry without a field. In the rules, replace the Long Meadow by "say that you do not know, and give the office's number".
> - **C.** Use the stronger model for guests, and add a rule: "The sheet may be incomplete. Check it carefully before you answer."

<details>
<summary>Check your answer</summary>

**B.** It closes the gap at three places. Eight entries in plain text take about 1,700 tokens, so they fit. If one day they do not, or if a field is missing, the program refuses the sheet when it is saved. That is at five in the morning, with the flight leader sitting in front of it. As long as the sheet saved last is not accepted, everybody who asks gets the office's number, and nobody gets an older sheet.

A would probably work tomorrow, but you sign for a season. The old rule stays. The next time a field is missing, for whatever reason, the guests are sent to the bull again.

C asks the model to find what is not there. The best that can come of it is a telephone number, and your test gives you no reason to rely even on that.

</details>

> **Tip.** A limit has two halves: the number, and what happens when it is reached. "Cut off the end" can be right for a long chat about nothing in particular. For a list in which every line sends somebody somewhere, it is better to stop and say so.

By three o'clock the changes are made. Before the assistant goes back to work, you try them on a few invented mornings and a real one.

> **Case question 6.** Which of these tests tells you the most about the new parts?
>
> - **A.** Two spoiled sheets, one after the other: a list that is far too long, and a list with an entry that has no field.
> - **B.** Today's sheet with its five balloons, because you know all the right answers.
> - **C.** An invented sheet with eight balloons and normal notes, because that is what comes tomorrow.

<details>
<summary>Check your answer</summary>

**A.** It is the only one of the three that the program has to refuse, once for each reason. B and C fit in plain text, so they would pass even if the refusal did not work at all. They are still good tests of the answers, so you run them too. But the part that failed this morning was the part for bad days, and only a bad sheet tries it.

</details>

All the answers for five and for eight balloons are right. Both spoiled sheets are refused, and a test guest then gets the office's number. Last, you send this morning's cut request 20 times with the new rule. Now the model gives the office's number every time.

## 6. A letter to twelve people

The party has had its breakfast at the company's expense, and it flies next weekend. The guests would like to know what happened. "Was it the artificial intelligence?" asks the one who turned seventy.

> **Case question 7.** Which sentence can you send?
>
> - **A.** "The assistant invented a meeting point. Such systems do that from time to time, and we are sorry."
> - **B.** "The programmer who changed the format of our sheet caused the mistake, and it has been corrected."
> - **C.** "Our program cut your balloon's entry short before the assistant read it, and an old rule of ours then named a field that we no longer use."

<details>
<summary>Check your answer</summary>

**C.** It says what the evidence shows. A blames the one part that did what it was told, and it promises the guests that it will happen again. B picks one person out of a chain. The new format did no harm on Thursday or Friday. It needed a limit that cuts in silence, a rule from March that nobody had cleared away, and a busy Saturday.

</details>

## 7. The case is closed

<details>
<summary>Close the case</summary>

The sheet was right, and the Magpie was its last entry. Since Thursday the sheet reached the assistant in a form that takes twice the tokens. On the first morning with five balloons it passed a limit of 1,800, and the program cut off its end without a word. The guests' request still had the Magpie's time and no longer its field. So the model followed a rule from March, and the rule led to the bull. The crew's request held one entry, far below the limit, and so the crew was sent to the right place.

| Suspect | Verdict | What decided it |
|---|---|---|
| The sheet | innocent | it names the orchard, and was last saved at 05:02 |
| The update | half of the cause | twice the tokens; harmless until it met the limit |
| The cache | innocent | a hit means the same text as the one just sent |
| The model | innocent | 20 of 20 right with the whole sheet |

The other half was not on your list: a limit that cuts in silence, and an old rule that covered the hole.

**What you still do not know.** You have never seen the request of 05:24. You have rebuilt it, and the size and the answers fit. You do not know whether a sheet was cut on some busy morning earlier in the summer, because the log goes back only thirty days. In those thirty days, today is the only morning at the limit. And the new rule is a request to the model, not a guarantee. A field that is wrong on the sheet will also still be wrong in the answer, and a guest who asked before a change of field does not hear of it. So on Sunday the office rings all eight parties, and it goes on doing so until you have seen a few busy mornings.

</details>

The strangest thing about the answer was the part that was right. A correct time beside a wrong place told you where to look, although we tend to stare at the error. When a model says something that nobody wrote today, ask who wrote it once, and what was missing when the model needed it.

## What to read next

- [Post 05 - The economics of context: pricing, caching, and latency](ctx-005), if you wanted to clear the cache. Its Section 4 has the rules of a hit.
- [Post 04 - Tokens, windows, and budgets](ctx-004), if you chose to take the limit out. Its Section 6 shows how to set one for each layer.
- [Post 07 - Write, select, compress, isolate](ctx-007) opens Part II, with four ways to decide what goes into a request.
