# 19 - Multimodal context: images, PDF pages, and audio

> **TL;DR.** Photographs, scanned pages, screenshots and speech enter the same context window as words, and they are paid for in the same tokens. In this post we count what they cost, decide page by page whether a document goes in as a picture or as text, and find a place for images that does not spoil the prompt cache. The picture you send, it turns out, is not always the picture that the model reads.

![The six layers of post 04's support agent as dashed bars of illustrative size, and an A4 page at 130 dpi, 1,075 by 1,520 pixels, cut into 39 by 55 patches, 2,145 tokens, carried by an arrow into layer 04 as a solid segment after its 2,500 tokens of text. The input grows from 10,500 to 12,645 tokens.](diagrams/01-page-in-the-window.svg)

*One scanned page, at 130 dots per inch (dpi), joins the support agent of [post 04](ctx-004). It costs the same per token as the text.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **An image costs one token for each patch of 28 by 28 pixels,** on Anthropic's API. An A4 page at 130 dpi takes 2,145 tokens on our three running models.
- **Above a cap, the image is shrunk before the model reads it.** A scan at 300 dpi and one at 600 cost the same and look the same to the model. For small print, send a crop.
- **Inside a PDF block, every page image is held to a lower cap,** at most 1,568 tokens, on every model.
- **Choose pixels or text page by page.** Tables, forms and handwriting go in as images, and prose as text. In our filing of 50 pages, that takes 61,450 tokens and not 107,250.
- **Visual retrieval finds what text recognition loses.** ColPali scored 81.3 against 66.1 on its own benchmark, with an index of 257.5 KB a page.
- **Speech is expensive as sound.** Half an hour takes 57,600 tokens as audio and about 6,000 as a transcript.
- **Stable images go in front, live ones last.** Shorten the history in large steps, on our models by compaction.

**Have ten minutes?** Read [Section 2](#2-how-images-consume-the-window) for the rule and its cap, [Section 3](#3-pdf-pages-pixels-or-extracted-text) for pixels against text, and [the case file](#case-file-the-seed-archive) to use both.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 03 - How LLMs actually read context](ctx-003), [Post 04 - Tokens, windows, and budgets](ctx-004).
>
> **Safe to skip?** Yes, if you can work out an image's tokens from its size, and know when a page should go in as pixels and where a screenshot belongs in a cached request.
>
> **After reading, you will be able to:**
>
> - Estimate how many tokens an image or a rendered page adds to a call from its pixel size, with the provider's published patch or tile rule.
> - Decide, per document or per page, whether to send pixels or extracted text, from whether the layout carries meaning and what each route costs.
> - Choose between visual retrieval and OCR-then-text RAG for a page-image corpus, and name what each keeps, loses and costs.
> - Lay out a multimodal request so that stable images stay in the cached prefix and per-turn screenshots are downscaled, sent last and retired many at a time.

---

## 1. The question: how do pixels and sound share a window built for words?

A seed bank has photographed its herbarium sheets: pressed plants with a printed label and, on some of them, a note in pencil. A curator sends one photograph to the assistant and asks what the collector wrote. "There is a pencil note below the label," it answers, "but it is too small to read." The curator opens the same file and zooms in. Every word is clear.

The file arrived undamaged. So why did the two of them not see the same picture? The answer is a matter of tokens, and it comes in Section 2.

Until now, this series treated the window as a place for words. A **vision-language model**, a large language model (LLM) that also reads images, takes both in one request. They share one budget and one attention ([post 03](ctx-003)).

The six layers of [post 02](ctx-002) stay. An image travels in the layer whose job it does:

- A page image that a search returns for this turn is layer 04, retrieved chunks.
- An image attached to the current request belongs to layer 06, the user instruction.
- A screenshot from an earlier turn belongs to layer 05, conversation history.

What changes is the arithmetic. The page in the first figure takes almost as many tokens as all the retrieved text beside it, so a budget that counts only text is wrong as soon as images arrive.

---

## 2. How images consume the window

The model cuts an image into small square patches and turns each into a vector, which enters the input beside the text tokens. Anthropic's ["Vision"](https://platform.claude.com/docs/en/build-with-claude/vision) page (like all documentation in this post, consulted on 23 December 2026) counts each patch of 28 by 28 pixels as one **visual token**. So an image of $w$ by $h$ pixels costs

$\lceil w/28 \rceil \times \lceil h/28 \rceil$

tokens, at the model's normal input price. An A4 page scanned at 130 dpi has 1,075 by 1,520 pixels, so it costs $39 \times 55 = 2{,}145$.

There are two limits, one for the longest edge and one for the tokens:

| Tier | Models | Longest edge | Most visual tokens |
|---|---|---|---|
| High-resolution | Claude 4.7 and later | 2,576 pixels | 4,784 |
| Standard | older ones, such as Claude Haiku 4.5 | 1,568 pixels | 1,568 |

Our running models, Claude Opus 5.6, Sonnet 5.6 and Haiku 5.5, are all on the high-resolution tier. The tier comes with the model, without any setting. An image over either limit is shrunk before it is read, to the largest size with the same proportions that meets both. ["Coordinates and bounding boxes"](https://platform.claude.com/docs/en/build-with-claude/vision-coordinates) gives the exact rule, with code.

> **Predict first.** The seed bank scans the same A4 page again, with twice as many pixels in each direction: 2,150 by 3,040. What does it cost on Claude Opus 5.6?
>
> - **A.** About 4,300 tokens, twice as many
> - **B.** About 4,750 tokens
> - **C.** About 8,400 tokens, four times as many

<details>
<summary>Check your prediction</summary>

**B.** Twice the pixels in each direction means four times the patches, $77 \times 109 = 8{,}393$. That is over the limit of 4,784, so the page is shrunk to 1,624 by 2,296 pixels and costs 4,756 tokens. You pay for a little over half of the patches that you scanned, and the model sees no more than you pay for.

</details>

[`image_tokens.py`](codebox) implements the rule, checked against Anthropic's own examples. This is its core:

```python
def visual_tokens(width, height):
    """One visual token per 28 x 28 patch, rounding each side up."""
    return math.ceil(width / PATCH) * math.ceil(height / PATCH)


def fits(width, height, max_edge, max_tokens):
    """Both limits have to hold. An image can pass the edge limit and still fail on its tokens."""
    return (math.ceil(width / PATCH) * PATCH <= max_edge
            and math.ceil(height / PATCH) * PATCH <= max_edge
            and visual_tokens(width, height) <= max_tokens)
```

![Two bar charts of the tokens of one A4 page on a shared axis. High-resolution tier, cap 4,784: 72 dpi 682, 130 dpi 2,145, 300 dpi 4,756. Standard tier of older models, cap 1,568: 72 dpi 682, 130 dpi 1,551, 300 dpi 1,551.](diagrams/02-tokens-by-resolution.svg)

*Below the cap, the tokens follow the area. Above it, extra pixels are neither paid for nor seen.*

<details>
<summary>Show the script's output for pages, photographs and screenshots</summary>

```text
one A4 page sent as an image
   72 dpi, 595x842: standard 595x842 = 682 tokens; high-res 595x842 = 682 tokens
  130 dpi, 1075x1520: standard 924x1307 = 1551 tokens; high-res 1075x1520 = 2145 tokens
  300 dpi, 2480x3508: standard 924x1307 = 1551 tokens; high-res 1623x2296 = 4756 tokens
1000 pages at 130 dpi on Claude Opus 5.6: 2145000 tokens, 8.58 dollars of input

herbarium sheet 4600x6600: read at 1600x2296, 4756 tokens; the note alone, 1000x400: 540 tokens
screenshot 1280x800: 1334 tokens; after 20 turns, all kept 26680, last 3 kept 4002
```

</details>

That explains the pencil note. The photograph has 4,600 by 6,600 pixels, and the model saw 1,600 by 2,296. A letter 24 pixels tall for the curator was about 8 pixels tall for the model. A sharper photograph would be shrunk to the same size, or rejected if a side passes 8,000 pixels. What helps is a crop: the note alone, 1,000 by 400 pixels, stays as it is and costs 540 tokens. Send it beside the whole sheet, so that the model still sees where it belongs.

> **Watch out.** A higher tier also raises the bill. On Claude Opus 4.6, 1,000 of our 130-dpi pages were shrunk to 1,551 tokens each and cost 7.755 dollars of input, at 5 dollars per million tokens. On Claude Opus 5.6, at 4 dollars, they cost 8.58 (["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing)).

So **resize on purpose**: decide what resolution the task needs, and scale to it in your application.

> **Tip.** If you ask for coordinates, a silent resize puts every point in the wrong place. Set `"transformations": {"oversized_image": "error"}` on the image block, and the application programming interface (API) returns an error that names the largest size that fits. Scaling the longest edge by hand is not enough: 2,576 by 1,932 pixels pass the edge limit and break the token limit. Overlooking that one, Anthropic says, is the most common cause of misaligned coordinates.

Other providers count differently, but tokens grow with the area, usually up to a cap. OpenAI (["Images and vision"](https://developers.openai.com/api/docs/guides/images-vision)) charges some models, such as GPT-5.1, GPT-4.1 and GPT-4o, a base amount plus an amount per 512-pixel tile, after scaling (85 and 170 tokens for GPT-4o). Newer models count patches of 32 pixels, times a factor.

---

## 3. PDF pages: pixels or extracted text

A page of a Portable Document Format (PDF) file can enter the window as an **image** or as **text**. The text comes from the file's own text layer or, for a scan, from optical character recognition (OCR), as in [post 10](ctx-010).

**Pass pixels when the layout carries meaning.** An image keeps tables, columns, figures, stamps, handwriting and ticked boxes, and which value stands beside which label. You pay for it on every call. Pixels suit forms, invoices, figures, complex tables, and scans without a reliable text layer.

**Extract the text when the words are the content.** For prose, a contract clause or a plain report, text says the same in a form that [post 09](ctx-009)'s search can chunk, embed and retrieve. It is often smaller too. With [post 04](ctx-004)'s 0.55 words per token for current Claude models, a page of 550 words (illustrative) takes 1,000 tokens, against 2,145 as an image at 130 dpi. A very dense page can turn this around, because text grows with the words, and an image only with its size.

> **Find the mistake.** A filing has 50 pages from a word processor: 40 of prose, and 10 of tables with merged header cells. A colleague writes the rule that sorts them:
>
> ```python
> def route(page):
>     return "text" if page["text_layer"] else "pixels"
> ```
>
> "Scans go in as images, and everything else as text. I tested it with twenty scans and twenty letters, and it made no mistake."

<details>
<summary>Show the mistake</summary>

**The rule asks whether there is text, and not whether the text is enough.** The ten tables have a perfect text layer, so they go in as text, and flattened into a run of numbers they lose what bound each value to its row and column ([post 10](ctx-010), Section 4). The test had no such page. The script's `route` also asks whether the layout matters. A parser that rebuilds the table as HTML (post 10) is the other cure. Check it on merged cells.

</details>

So avoid one method for the whole corpus. Here is the filing, sent in four ways (illustrative sizes, input on Claude Haiku 5.5):

| Every call sends | Tokens | Dollars |
|---|---|---|
| all pages as text | 50,000 | 0.0050 |
| routed: prose as text, tables as images | 61,450 | 0.0061 |
| all pages as images | 107,250 | 0.0536 |
| the PDF itself, text and image of each page | at most 128,400 | at most 0.0642 |

All text, taken straight from the text layer, is cheapest, and it flattens the ten tables. Routing keeps them for 11,450 tokens more, and takes 45,800 fewer than all images. After the second row the price jumps, because Claude Haiku 5.5 charges five times as much for a prompt above 100,000 tokens ([post 05](ctx-005)).

### What a provider does with a whole PDF

**Anthropic** converts each page into an image and adds the page's extracted text (["PDF support"](https://platform.claude.com/docs/en/build-with-claude/pdf-support)). You pay for both: typically 1,500 to 3,000 tokens of text per page, plus the image. That is worth it when the questions need the words *and* the layout.

The page image is fitted to the standard tier, at most 1,568 tokens, **on every model**. So a page can arrive with less detail inside a PDF than as an image that you rendered yourself.

**Google** (["Document understanding"](https://aistudio.google.com/docs/document-processing)) counts a flat 258 tokens per page for Gemini 2.5. On Gemini 3 and 4 a page takes about 560 by default, and you can ask for about 280 or 1,120. Gemini 2.5 and 3 also read the PDF's embedded text at no extra charge. On Gemini 4 models that text, when it is sent, is billed.

> **Watch out.** Neither route is free of errors. OCR can misread a character, and Anthropic warns of mistakes with low-quality, rotated or very small images. Either way, a wrong digit becomes a confident wrong answer, so measure both routes on your worst scans.

---

## 4. Multimodal retrieval: ColPali against OCR-then-text RAG

With 10,000 pages, a search has to find the right one first, and the same choice returns.

**OCR-then-text RAG** (retrieval-augmented generation) is the traditional path: recognise the text of every page, chunk and embed it, and retrieve with the hybrid pipeline of [post 11](ctx-011). It works, but it inherits every OCR error and loses what the layout said. A chart becomes at best a caption, and a drawing becomes nothing.

**Visual retrieval** embeds the picture of the page, with no OCR step. The reference technique is **ColPali** (Faysse et al., ["ColPali: Efficient Document Retrieval with Vision Language Models"](https://arxiv.org/abs/2407.01449), 2024, published at the International Conference on Learning Representations, ICLR 2025). It takes the late interaction that [post 17](ctx-017) explains for ColBERT, and applies it to image patches instead of text tokens. A page keeps one vector per patch, $\mathbf{d}_j$, and the query one per token, $\mathbf{q}_i$. The score is MaxSim: for each query token, take the best match among the patches, and add these maxima up.

$s(q, d) = \sum_i \max_j \mathbf{q}_i \cdot \mathbf{d}_j$

So a question about a bar chart can match the page that holds it, although the chart never was text.

![Two pipelines. OCR then text RAG: OCR and parse, where layout and charts are lost and misread characters enter, chunk, embed and score, top-k chunks into layer 04. ColPali: embed the patches with no OCR, MaxSim, top-k pages into layer 04. Average nDCG@5 66.1 against 81.3; 8.60 KB a vector against 257.5 KB a page.](diagrams/03-ocr-vs-visual-retrieval.svg)

*Visual retrieval keeps the layout that OCR drops, and pays for it with a larger index.*

The paper introduces ViDoRe, a benchmark of ten page-retrieval tasks. Its score is the normalised discounted cumulative gain at 5 (nDCG@5), from 0 to 100, which rewards the right page near the top. The averages in Table 2:

| Route | nDCG@5 |
|---|---|
| OCR text, ranked by keywords with BM25 (Best Matching 25) | 65.5 |
| OCR text, BGE-M3 embeddings | 66.1 |
| The best text pipeline: captions added, BGE-M3 | 67.0 |
| ColPali | 81.3 |

The gap differs from task to task, so measure it on your own pages. The price is storage. Table 4 gives 257.5 kilobytes (KB) per page for ColPali with 16-bit numbers, and 8.60 KB for one BGE-M3 vector, of which a text pipeline typically keeps two to five per page.

Use visual retrieval for slides, dashboards, forms and papers full of figures, where OCR loses what the questions need. Stay with text for clean prose with a reliable text layer. It is cheaper to store and works with the rest of this series.

---

## 5. Screenshots for computer-use agents

A **computer-use agent** looks at a screenshot, clicks or types, and gets the next screenshot, so its history is a stream of images. On Anthropic's API each one is returned as a tool result (["Computer use tool"](https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool)), and OpenAI's ["Computer use"](https://developers.openai.com/api/docs/guides/tools-computer-use) guide describes the same loop.

**Images pile up quickly.** Anthropic puts a screenshot at roughly 1,000 to 1,800 tokens, and one of 1,280 by 800 pixels takes 1,334. After 20 turns (illustrative), an agent that keeps them all carries 26,680 tokens of pixels, against 4,002 for the last three.

**Choose the size yourself.** Anthropic recommends 1,024 by 768 or 1,280 by 720 pixels for desktop tasks, 1,280 by 800 or 1,366 by 768 for web applications, and nothing above 1,920 by 1,080. The model answers with coordinates in the pixels of the screenshot, so keep the scale factor and convert each click back to the real display.

One rule differs from Section 2: an oversized picture in a message is shrunk, but an oversized screenshot in a computer-use tool result is rejected.

> **Predict first.** An agent on Claude Sonnet 5.6 works on a display of 2,560 by 1,600 pixels. Its developer checks that both sides are under 2,576 and returns the screenshots unchanged. What happens?
>
> - **A.** They pass, and each costs more than 5,000 tokens.
> - **B.** They are shrunk a little, and the clicks land slightly off target.
> - **C.** The first screenshot ends the run with an error.

<details>
<summary>Check your prediction</summary>

**C.** The edges fit, but $92 \times 58 = 5{,}336$ tokens are over the limit of 4,784, and in a tool result that is an error. B is what would happen to the same picture in an ordinary message. Halve both sides to 1,280 by 800, and double each coordinate that comes back.

</details>

### Shortening the history

Once the model has acted on a screen, a note such as "opened the settings, changed the time zone" is far cheaper than the pixels. That is [post 12](ctx-012)'s compress operation, applied to images. How to do it depends on the model.

**On models with preserved thinking,** which include our three, do not remove old screenshots yourself. Each block of thinking that you send back is bound to everything that came before it. Take out an old screenshot, and the thinking after it becomes invalid. Claude Opus 5.6 and Sonnet 5.6 then reject the request, unless a beta setting drops those blocks, and Haiku 5.5 may (["Prefix checks on thinking blocks"](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/prefix-checks)). Anthropic recommends compaction on demand instead, a beta feature that replaces the messages so far with a summary.

**On other models,** remove several at a time. Anthropic suggests keeping the last three screenshots and pruning every 25 turns. If you drop one on every turn, the cache behind the change is lost on every call. A batch pays that price once.

> **Good to know.** The API can also clear old tool results on its side ([post 12](ctx-012)). That saves tokens and leaves the thinking valid, but cleared screenshots still count towards the limits on a request. Above 20 images, for example, no side of any image should exceed 3,000 pixels.

---

## 6. Audio and transcription

Speech has two ways into the window. With **transcription**, a speech recognition model turns it into ordinary text. With **native audio input**, the model encodes the sound itself into tokens, as a vision model encodes an image. Claude models take text and images only, so our example is Gemini.

Native audio keeps what a transcript drops: tone, hesitation, who is speaking, background sounds. Its cost grows with the time. Google's ["Audio understanding"](https://aistudio.google.com/docs/audio) page counts 32 tokens per second, 1,920 a minute, with up to 9.5 hours in one prompt. (For Gemini 3 and 4, its ["Media resolution"](https://aistudio.google.com/docs/media-resolution) page lists 25 per second, so ask the token counter.)

> **Predict first.** The seed bank interviews farmers about their old varieties. One interview lasts 30 minutes, at about 150 words a minute, and takes 57,600 tokens as audio. How large is the transcript?
>
> - **A.** About a tenth of that
> - **B.** About half
> - **C.** About the same, because it holds the same words

<details>
<summary>Check your prediction</summary>

**A.** The transcript has 4,500 words. By the usual rule of three quarters of a word per token, that is 6,000 tokens, and about 8,200 on a current Claude model. The audio is billed by the second, whether anybody speaks or not.

</details>

So transcribe by default: a transcript is small, and easy to store, chunk and search. Keep native audio for tasks in which *how* something was said is part of the answer.

---

## 7. Multimodal caching and token accounting

**Images have no separate budget.** A prompt with 30,000 tokens of text and 20,000 of images (illustrative) is a prompt of 50,000 tokens: for the window, for the bill, and for the prefill that delays the first word ([post 05](ctx-005)).

**Images can be cached too.** Anthropic's ["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) page lists images and documents in user messages among the blocks that can be. The prices are those of [post 05](ctx-005): a write costs 1.25 times the input price for five minutes and 2 times for an hour, and a read 0.05 times on Claude Opus 5.6 and Sonnet 5.6 and 0.1 times on Haiku 5.5. A reference image that stays the same over many turns is a good candidate.

A hit needs identical text *and images* up to the breakpoint, the block that you marked. That decides where images go:

![Two layouts of one call with breakpoints after layer 02 and after a reference page image. Top: this turn's screenshot sits in layer 03, before the reference page; only 01 and 02 are read from the cache. Bottom: the reference page follows layer 02 and the screenshot travels with 06; the reference page is read from the cache too.](diagrams/04-image-cache-boundary.svg)

*An image that changes on every call ends the reusable prefix wherever it sits.*

**Stable images go early, and live images go last.** Put a reference page or fixed diagram right after layers 01 and 02, with a breakpoint behind it. This turn's screenshot travels at the end, with layer 06. That holds for requests built anew. An agent loop only appends: new memory, chunks and screenshots go behind the history, because a change in front of it also invalidates the thinking (Section 5).

> **Find the mistake.** An agent has a reference page at the front of its messages, cached, and compacts its history on turn 40. Its developer says: "The page is safely in the cache, so the agent still has it after the summary."

<details>
<summary>Show the mistake</summary>

**A cache saves work, and it does not add anything to a request.** The model sees what the request sends. Compaction replaces all the messages so far with a summary in words, and the page was one of them. Anthropic's page on [compaction on demand](https://platform.claude.com/docs/en/build-with-claude/compaction-on-demand) says so: images inside the summarised messages are gone. Send the reference page again after the summary, and set a new breakpoint.

</details>

> **Tip.** Check your layout on a live call. Anthropic's caching page also says that adding or removing images anywhere affects the cached messages, while its computer-use guide caches turns that each bring a new screenshot. The `usage` block shows what was reused (`cache_read_input_tokens`), and whether your token estimate was right.

---

## Case file: the seed archive

The seed bank, which is invented like its numbers, inherits a collector's archive. You decide how each part reaches the assistant.

**The paper.** There are 6,000 typed index cards, one per seed sample, whose text layer has been checked, and 1,200 handwritten field-book pages with sketches of pods and leaves. Researchers ask for sketches as well as names. An index of patch vectors would take about 1.5 GB for the cards and 0.3 GB for the field books.

> **Case question 1.** What goes into a visual index?
>
> - **A.** Everything, because ColPali scored 81.3 against 66.1
> - **B.** Only the field books
> - **C.** Nothing, because a better OCR engine reads handwriting too

<details>
<summary>Check your answer</summary>

**B.** ColPali also led on text-heavy pages in its paper, but short typed cards with checked text are an easy case for a text index, at about 52 MB against 1.5 GB. Test that on twenty real questions. In the field books, part of the content is drawings. The best OCR engine would return the words around a sketch, and not the pod with the curved tip.

</details>

**The voices.** There are 90 interviews of 30 minutes. A linguist asks which farmers mention a bitter bean, and whether the oldest of them sounds sure of its name. The assistant can pass audio to a Gemini model.

> **Case question 2.** What do you set up?
>
> - **A.** Transcripts of all interviews, and the audio of single passages on request
> - **B.** Native audio for all interviews, because a transcript loses the tone
> - **C.** Transcripts only, with a note where the speaker hesitates

<details>
<summary>Check your answer</summary>

**A.** The first question is about words, and a search in the transcripts answers it. The second is about tone, and it concerns one passage. At 32 tokens a second, two minutes of audio take 3,840 tokens, and all 90 interviews 5,184,000. For C, somebody would have to know beforehand which hesitation will matter.

</details>

**The key.** One PDF page shows 60 tiny drawings of seeds. Two species differ by a fine ridge, and Claude Opus 5.6, which gets the PDF, confuses them. On paper the ridge is easy to see.

> **Case question 3.** What do you try first?
>
> - **A.** Scan the page again at 600 dpi and send the new PDF.
> - **B.** Explain in the prompt that the ridge decides.
> - **C.** Cut the two drawings out of the original 300-dpi scan and send them as images.

<details>
<summary>Check your answer</summary>

**C.** Inside a PDF, a page image gets at most 1,568 tokens on every model. For 60 drawings that is about 26 patches each, whatever the scan. A sharper PDF is shrunk to the same size, and no instruction brings back a line that the shrinking removed. Cut from the 300-dpi scan, each drawing has about 400 by 350 pixels, or 195 patches.

</details>

<details>
<summary>Close the case</summary>

Text index for the cards, visual index for the field books, transcripts for the voices, and crops for the key. The model gets pixels or sound only where words would lose the answer, and then at a size that you chose. Keep every original scan and recording, because the next question may need what today's version left out.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Leaving images out of the token budget.
2. Raising the resolution past the cap, where a crop would help.
3. Checking the longest edge and forgetting the token limit.
4. Sending a whole corpus as pixels, or all of it as text.
5. Trusting OCR or a vision model without a sample.
6. Placing a live screenshot in front of stable content, or removing old ones turn by turn.

---

## Further reading

- Anthropic, ["Vision"](https://platform.claude.com/docs/en/build-with-claude/vision) and ["Coordinates and bounding boxes"](https://platform.claude.com/docs/en/build-with-claude/vision-coordinates): patches, tiers and resizing.
- Anthropic, ["PDF support"](https://platform.claude.com/docs/en/build-with-claude/pdf-support) and ["Computer use tool"](https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool): pages as text and image, and screenshots.
- Anthropic, ["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).
- OpenAI, ["Images and vision"](https://developers.openai.com/api/docs/guides/images-vision) and ["Computer use"](https://developers.openai.com/api/docs/guides/tools-computer-use): tiles, patches and the loop.
- Google, ["Document understanding"](https://aistudio.google.com/docs/document-processing) and ["Audio understanding"](https://aistudio.google.com/docs/audio) (Gemini API).
- Faysse, M. *et al.*, ["ColPali: Efficient Document Retrieval with Vision Language Models"](https://arxiv.org/abs/2407.01449) (2024, ICLR 2025): visual late interaction and ViDoRe.
- Khattab, O. and Zaharia, M., ["ColBERT: Efficient and Effective Passage Search via Contextualized Late Interaction over BERT"](https://arxiv.org/abs/2004.12832) (2020): the mechanism that ColPali applies to patches.

---

## What to read next

- **[Post 20 - Evaluation](ctx-020):** how to measure whether a pipeline finds and answers correctly before you trust it.
- **[Post 10 - Data ingestion and document pipelines](ctx-010):** the text side of Section 3, with text layers, OCR and layout-aware parsing.
