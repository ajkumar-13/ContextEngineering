# 10 - Data ingestion and document pipelines

> **TL;DR.** An assistant built on a large language model (LLM) usually searches text that somebody got out of the documents first. That step is called **ingestion**, and its worst mistakes raise no error: the pipeline runs, the index fills up, and a wrong answer appears weeks later. In this post we follow a document from the file to the index, damage it in several ways that look harmless, and see what each one leaves behind. Then we keep the index up to date when the documents change.

![Six stages joined left to right: source, parse, clean, enrich, chunk, index. Braces mark the first four as deciding which text exists and the last two as post 11's subject. A select arrow runs from the index to 04 Retrieved chunks; red notes mark a table cell dropped at parse and an origin not recorded at enrich.](diagrams/01-ingestion-pipeline.svg)

*Each stage works on what the one before it left. Layer 04, retrieved chunks, is the part of the model's window that a search fills.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Read the parser's output before you tune the search.** Text that was lost on the way in cannot be found by any embedding model or reranker.
- **A PDF can be three different things.** Read its stored text first, use character recognition for scans, and use a layout-aware parser where columns or tables come out mangled.
- **A flattened table keeps its numbers and loses their meaning.** In our toy table, one empty cell moves a price of 25 dollars into the wrong column. Markdown or HTML keeps the grid.
- **Headers, footers and menus are not content.** They were 45% of the words in a toy document. A rule that removes them can also remove real measurements.
- **Record the origin at ingest:** source, page, section, date and type. Citations, conflicts and filters depend on it.
- **Embed only what changed, and delete what it replaces.** Compared page by page, one inserted page can still make a whole manual look new.

**Have ten minutes?** Read [Section 4](#4-tables-and-structure-the-hardest-case) for tables, [Section 8](#8-incremental-re-indexing-and-change-detection) for updates, and [the case file](#case-file-three-answers-about-a-tug) for a better parser that changes nothing.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 09 - Select strategies](ctx-009).
>
> **Safe to skip?** Yes, if every document type in your corpus has a tested parser, tables keep each cell bound to its headers, every chunk carries its source, page and date, and a one-page edit re-indexes only that page.
>
> **After reading, you will be able to:**
>
> - Choose a parsing strategy for a source file (born-digital extraction, OCR or a layout-aware parser) and name what escalates from one to the next.
> - Preserve tables and reading order through parsing, and check a parsed table cell against the source.
> - Strip boilerplate before chunking: main-content extraction for web pages, and repeated headers, footers and navigation.
> - Attach provenance at ingest (source, page, section, timestamp, document type) and name what citations, conflict resolution and filtering need from it.
> - Re-index incrementally with content hashes, so that a changed page is re-embedded and its old chunk replaced while unchanged pages are skipped.

---

## 1. The question: what decides which tokens can ever be retrieved?

A shipyard builds an assistant for its mechanics. The demonstration runs on three tidy Markdown files, and every answer is right. Then the yard loads its archive: decades of manuals, drawings, tables and scanned service records. A mechanic asks for the test load of a cargo winch and is told that no document mentions it. The mechanic takes the binder off the shelf. There it is, on page 212.

The shipyard is invented, and the bug is common. The loader had reported no errors, and page 212 was in the index, with its number.

> **Predict first.** Page 212 was scanned, so its file holds a photograph of the page. The loader collects the characters that a file stores. What is in the chunk for page 212?
>
> - **A.** Nothing, or next to nothing
> - **B.** The right text, with a few misread letters
> - **C.** The photograph, which the search cannot read

<details>
<summary>Check your prediction</summary>

**A.** A photograph of text contains no characters, so there was nothing to collect. An empty result is not an error, and the loader went on. Misread letters appear only when a program tries to recognise the characters in the picture, and nobody had started one.

</details>

Retrieval-augmented generation (RAG) puts the chunks that a search selects into layer 04, retrieved chunks ([post 02](ctx-002)). [Post 09](ctx-009) tunes that search and [post 11](ctx-011) builds it, and both assume clean text: paragraphs in reading order, tables that are still tables. Real collections hold Portable Document Format (PDF) files from design tools, scans, web pages thick with cookie banners, slide decks, and spreadsheets whose meaning lives in the grid.

In our story, the embedding model, the reranker and the database all work. The scan held no characters, so the answer never entered the index. No search setting can bring it back. Recall@N, the share of the relevant chunks that reach the top N candidates, may not even show the loss, if the test questions were written from the chunks in the index.

> **Tip.** Before you tune retrieval, read the text that the parser produced. Retrieval scores draw attention because they are easy to measure, and often nobody owns the parsing script. Opening a few extracted documents is the cheapest check there is.

---

## 2. The six stages of an ingestion pipeline

Whatever the sources are, we split the work into the six stages of the first figure:

- **Source**: fetch the raw bytes and record where they came from, such as a document management system, a crawl or a wiki export.
- **Parse**: turn bytes into structured text, and keep reading order, headings and tables.
- **Clean**: remove what is not content, and normalise whitespace and encoding.
- **Enrich**: attach metadata, so that the text carries its **provenance**, the record of its origin. (Post 08's "enrich", a context for each chunk, comes after chunking.)
- **Chunk**: split the text into the units that retrieval returns.
- **Index**: embed each chunk, and write it to the vector index and to a keyword index such as BM25 (Best Matching 25).

The last two belong to [post 11](ctx-011). In the words of [post 07](ctx-007), the whole pipeline is a write, the offline side of RAG that [post 08](ctx-008) sketches. Every later select into layer 04 reads what it stored.

Why separate the stages? So that you can inspect them one after the other. If the extracted text is wrong, no chunk size repairs it, so begin at the source and stop at the first stage whose output is bad.

> **Good to know.** Four short scripts in the [code panel](codebox) act out these stages, on toy inputs written into the files. They use only Python's standard library and make no network call. A real pipeline puts a parser's output in place of the toy, and keeps the checks.

---

## 3. Parsing PDFs: three strategies, three situations

For ingestion, a PDF is one of three things: digital text in a simple layout, digital text in columns or tables, or a scan. A single code path for all of them works on the first kind and fails silently on the others.

### Born-digital text extraction

A PDF exported from a word processor or a web page is **born digital**: it stores its characters, each with a position on the page. That is its **text layer**. Libraries such as pdfminer.six, pdfplumber (built on pdfminer.six) and PyMuPDF read it quickly and without a model. It costs next to nothing, so try it first.

Its weak point is order. As the documentation of [pdfminer.six](https://pdfminersix.readthedocs.io/en/latest/topic/converting_pdf_to_text.html) says, a PDF "does not contain anything that resembles paragraphs, sentences or even words". (A file tagged for accessibility can add such structure.) The library has to rebuild them from positions. PyMuPDF, by default, returns the text [in the order](https://pymupdf.readthedocs.io/en/latest/app1.html) in which the creator of the file wrote it. Check licences too: PyMuPDF is AGPL or commercial.

> **Find the mistake.** A developer reports: "Our library gave us the footer before the heading. Now I sort all words from top to bottom, and within a line from left to right. That is how people read, so reading order is solved."

<details>
<summary>Show the mistake</summary>

**It is how people read a page with one column.** On a page with two, the sort takes the first line of the left column, jumps over the gap, and goes on with the first line of the right one. No word is lost and no error is raised. Only the sentences are gone.

</details>

[`reading_order.py`](codebox) does this to a toy page with two columns:

```text
by position: Refunds over 500 dollars Shipping is free on orders need a manager's approval above 50 dollars to the within two working days. mainland only.
by column:   Refunds over 500 dollars need a manager's approval within two working days. Shipping is free on orders above 50 dollars to the mainland only.
```

The first line braids two policies together, each in three pieces. If nobody looks, that is what reaches the index.

### Layout-aware parsing

A **layout-aware parser** first detects the regions of a page (title, paragraph, table, figure, caption). Then it emits the text in reading order with its structure kept, for example as Markdown. It suits papers with several columns, forms and invoices. It is also heavier, because many such parsers run a detection or vision model.

### OCR for scans

A scan is a picture of text. **Optical character recognition (OCR)** recognises the characters from the pixels. Tesseract (Smith, 2007), developed at Hewlett-Packard and open-sourced in 2005, is the long-standing open-source engine. Cloud services and vision-language models are alternatives, usually at a higher cost per page.

OCR makes errors of its own: it reads "rn" as "m", or drops a decimal point. So measure its character accuracy on a sample of your corpus before you trust the rest.

> **Watch out.** A scan can have a text layer. Tesseract, for one, can write a PDF with invisible text over the picture. Such a file passes the test "is there any text?", and its text is only as good as the OCR that once made it.

### Which one, and when?

**Try born-digital extraction. If the text layer is empty or unreadable, or the page is an image, use OCR. If reading order or tables come out mangled, escalate to a layout-aware parser.** A scan with columns or tables may need both, since recognising characters does not restore a grid. One corpus often needs all three strategies, because it holds all three kinds of PDF.

![A decision walk for one PDF: try born-digital extraction; if the text layer is empty or unreadable, or the page an image, use OCR; else if reading order or tables are mangled, use a layout-aware parser; else index the born-digital text. Each strategy carries its risk.](diagrams/02-pdf-decision.svg)

*Start cheap and escalate on evidence. Whichever way a file goes, read a sample of its text before you index it.*

---

## 4. Tables and structure: the hardest case

A damaged table still looks like text, so the damage is easy to miss. To us, a table is a grid, and a cell means something because of its row and its column. A careless reader keeps only the words. This excerpt from [`flatten_table.py`](codebox) takes every non-empty cell, left to right and top to bottom:

```python
def flatten(header, rows):
    """What a reader of glyphs produces: every non-empty cell, left to right, top to bottom."""
    cells = header + [c for r in rows for c in r]
    return " ".join(c for c in cells if c)
```

> **Predict first.** We flatten a small price table (illustrative prices), and this is all that arrives in the window:
>
> `Product Basic Pro Product A $10 $20 Product B $15 $30 Product C $25`
>
> What does the Basic tier of Product C cost?
>
> - **A.** 25 dollars
> - **B.** There is no Basic tier for Product C.
> - **C.** This text does not say.

<details>
<summary>Check your prediction</summary>

**C.** One price is missing in the last row, and nothing shows which. If you count positions, which works for the other two products, the 25 dollars land under Basic. In the source they stand under Pro, and the Basic cell is empty. Answer B is what the table says, and you cannot know it from this line. A model that reads the chunk is in the same position, and it may well answer A.

</details>

![A pricing table with Product C's Basic cell empty, outlined in red; the same table flattened to one stream, read back so that Product C's Basic price is 25 dollars, marked wrong; and the table as Markdown, where that cell stays empty.](diagrams/03-table-flattening.svg)

*Every number survives. What said where each one belongs does not.*

Even when every cell is full, someone has to count positions to bind `$30` to Product B and Pro, and a model does that unreliably.

<details>
<summary>Show the script's output</summary>

The script reads the stream back into a grid by position, the only cue that is left. Then it asks two questions of the stream and of the Markdown table.

```text
flattened: Product Basic Pro Product A $10 $20 Product B $15 $30 Product C $25
  read back by position, Product A: {'Basic': '$10', 'Pro': '$20'}
  read back by position, Product B: {'Basic': '$15', 'Pro': '$30'}
  read back by position, Product C: {'Basic': '$25'}
as Markdown:
| Product | Basic | Pro |
|---|---|---|
| Product A | $10 | $20 |
| Product B | $15 | $30 |
| Product C |   | $25 |
  Product B, Pro: flat stream says $30, Markdown says $30
  Product C, Basic: flat stream says $25, Markdown says (empty)
```

</details>

### Keep the grid

A table-aware parser emits the table as **Markdown or HTML** (HyperText Markup Language). Rows, columns and headers are then explicit in the text, and an empty cell stays empty. Choose HTML when cells span several rows or columns, as in many invoices and financial statements: its `rowspan` and `colspan` have no Markdown equivalent.

To get there, a parser has to find the table and reconstruct its cells. Table-recognition models do this, such as the Table Transformer, trained on the PubTables-1M dataset ([Smock et al., 2022](https://arxiv.org/abs/2110.00061)), and so do the parsers of Section 6. For born-digital files, pdfplumber and PyMuPDF have table finders that need no model. If tables carry your answers, test this ability first: **compare parsed cells with the source, including one beside an empty cell.**

> **Watch out.** A good table can still be damaged one stage later. If a chunk boundary falls inside it, the rows after the boundary arrive without their header, and `| Product C |   | $25 |` alone says little. Repeat the header row in every chunk of a long table.

Spreadsheets are a close relative. Write out a sheet as a grid, one row per record with the headers kept, and put the names of the sheet and its columns into the metadata.

---

## 5. HTML and boilerplate

With a web page, the text is easy to get, and there is too much of it. Navigation bars, footers, cookie banners, related-article lists and share buttons can outweigh the article. Once embedded, each of them is one more thing for a search to match by mistake.

**Main-content extraction** isolates the article and discards the rest. Two mature open-source tools do it with heuristics such as text length and link density, the share of text that sits in links:

- **Readability**, from Mozilla, is the library behind Firefox Reader View.
- **Trafilatura** ([Barbaresi, 2021](https://aclanthology.org/2021.acl-demo.15/)) is built for collecting text at corpus scale. Its paper reports that it performed significantly better than other open-source tools, in its own evaluation and in external benchmarks.

Two kinds of **boilerplate**, text that repeats and says nothing, deserve a pass of their own.

**Navigation repeated across a site.** Every page of a documentation site shares one sidebar. Embedded once per page, it fills the index with near-identical chunks that match any query naming a section. Remove such blocks across documents in the clean stage.

**Running headers and footers.** They repeat on every page of a PDF, so every chunk near a page boundary carries `Confidential, page 2 of 3`. A query with the word "confidential" or the company's name then finds chunks for the wrong reason. Precision@k, the share of the packed chunks that are relevant, can fall.

This excerpt from [`strip_furniture.py`](codebox) masks the digits of each line, then drops every line whose shape appears on at least 60 percent of the pages (an illustrative threshold):

```python
def shape(line):
    """A line with its digits masked, so 'page 1 of 3' and 'page 2 of 3' count as one line."""
    return re.sub(r"\d+", "#", line.strip().lower())


def strip_furniture(pages, min_share=0.6):
    """Drop every line whose shape appears on at least min_share of the pages."""
    seen = Counter(s for page in pages for s in {shape(ln) for ln in page})
    furniture = {s for s, n in seen.items() if n / len(pages) >= min_share}
    kept = [[ln for ln in page if shape(ln) not in furniture] for page in pages]
    return kept, sorted(furniture)
```

On a toy policy document of three pages, it removes 27 of 60 words, or 45 percent. With longer pages the share is smaller.

<details>
<summary>Show the script's output</summary>

```text
repeated lines dropped: ['acme ltd refund policy', 'confidential, page # of #']
words before 60, after 33: 27 words (45%) were page furniture
  page 1: Refunds are paid to the original card. A refund over 500 dollars needs a manager's approval.
  page 2: Approval is given within two working days. Refused refunds can be appealed once.
  page 3: Store credit never expires.
```

</details>

It works, so we try it on a pump manual.

> **Predict first.** The manual has three pages and describes one bolt on each. The pages contain the lines "Torque: 45 Nm", "Torque: 60 Nm" and "Torque: 80 Nm". What does the function do with them?
>
> - **A.** It keeps them, because the three numbers differ.
> - **B.** It deletes all three.
> - **C.** It keeps the first and deletes the repeats.

<details>
<summary>Check your prediction</summary>

**B.** With the digits masked, all three become `torque: # nm`. That shape stands on every page, so it counts as furniture. We tried it, and the lines were gone. The mask that catches the page numbers also hides the only part that mattered. To protect such lines, look for furniture only near the top and bottom edge of the page.

</details>

> **Tip.** Read two samples after cleaning. In the text that was kept, a cookie banner or a `page 14 of 210` means that the cleaner is not done. In the list of dropped lines, a measurement means that it did too much.

---

## 6. Layout-aware parsers as a class

Extraction, OCR, tables, reading order and boilerplate are a lot to assemble from separate libraries. A class of document parsers packs most of it behind one call. Here are three examples, not recommendations, as their documentation described them on 23 December 2026:

- **Docling**, started by IBM Research Zurich, has MIT-licensed code, while its models carry their own licences. It parses PDF, Word, PowerPoint, Excel, HTML, image and other files, with page layout, reading order, table structure and OCR for scans. It exports Markdown, HTML and JavaScript Object Notation (JSON), among others.
- **Unstructured** has an open-source library that splits documents into typed elements, such as titles, narrative text and tables, in a JSON schema of its own. The documentation calls it "a starting point for quick prototyping" and lists its limits: "Not designed for production scenarios", weaker table extraction than the hosted product, and no access to that product's fine-tuned OCR models.
- **LlamaParse**, from LlamaIndex, is a commercial service, hosted by the company or deployed in your own cloud, and called through an application programming interface (API) or software development kits. It returns Markdown, text or JSON.

Read the documentation again on the day you choose.

**Adopt a parser** when your corpus is mixed, with PDFs, scans, slides and tables. The alternative is a set of scripts per format that you maintain yourself. **Assemble from libraries** when the corpus is narrow and stable, such as the born-digital PDFs of one supplier. A text-layer library plus a table pass can do that job at a fraction of the cost.

> **Watch out.** An adopted parser still errs on hard tables and unusual layouts. It changes how much you build, and not whether you check. Sample the output, compare tables with the source, and measure quality on a held-out set of documents.

---

## 7. Metadata and provenance at ingest

Once a page has become a chunk, the chunk no longer shows which page it was, unless somebody wrote that down on the way. Written at ingest, provenance costs almost nothing. To add it later, you have to go back to the files and ingest them again.

So the enrich stage gives every chunk at least five fields: its **source** (path or web address), **page** (or slide, or sheet), **section** (the nearest heading), **timestamp** (when the source last changed) and **document type**. If your corpus has several languages, add the **language**. In the toy corpus of [`reindex.py`](codebox), an edited page looks like this:

```text
manifest row for refunds.pdf p2:
  source=refunds.pdf, page=2, section=Approval, type=pdf, modified=2026-10-12, hash=1c9875b4b381, chunk=refunds.pdf#p2@1c9875
```

This pays off in three places:

- **Citations.** In [post 11](ctx-011), the model cites the header of each packed chunk, so that the user can check the source. The header is built from these fields.
- **Conflict.** If an old policy and its replacement both reach the window, source and timestamp let it say which one wins. That stamp, with a precedence rule in the system prompt ("when sources disagree, the most recent one wins"), is the first fix for conflict in [post 06](ctx-006).
- **Filters.** [Post 09](ctx-009) narrows a search to one document, date range, type or language. That needs the fields on every chunk.

The row above belongs to a **manifest**, the record of what is in the index. It has a row per source document (in our script, per page) with the content hash and the chunk ids. In production, add the versions of the parser and the embedding model, and the ingest time. Then the manifest can answer "what changed in the index, and what parsed it?". [Post 11](ctx-011) keeps the same table from the side of the index.

---

## 8. Incremental re-indexing and change detection

Documents are added, revised and withdrawn, so an index that was right at launch drifts out of date. For a small corpus you can embed everything again after each change. For a large one that is wasteful, and production pipelines update only what changed.

They notice a change by **content hashing**. A hash is a short fingerprint of a text, and in practice two different texts have different ones. The manifest stores one per document and one per page. On each run, a document falls into one of four cases:

- **Unchanged:** the document's hash matches. Skip it. If little changes from day to day, that is most of the corpus.
- **Changed:** the document's hash differs. Compare the pages, embed only the changed ones, and *replace* their old chunks.
- **Deleted:** in the manifest, no longer in the source. Remove its chunks from both indexes.
- **New:** in the source, not in the manifest. Parse and index it.

Here, one page is one chunk. If chunks overlap or cross pages, compare chunk hashes instead.

> **Watch out.** Replacing takes two steps, and the second is easy to forget. If the changed page is embedded and its old chunk stays, both versions are found, and the answer wavers between the old rule and the new. Your own pipeline has then created a conflict. [Post 11](ctx-011) lists such stale chunks among the ways in which RAG fails in production.

[`reindex.py`](codebox) runs a toy corpus twice. In between, page 2 of `refunds.pdf` was edited, `faq.md` was withdrawn and `warranty.md` was added. The file `shipping_copy.html` has the same text as `shipping.html`.

![A table of the second run of reindex.py: two refunds.pdf pages and shipping.html skipped, refunds.pdf page 2 replaced, shipping_copy.html not indexed as a duplicate, warranty.md embedded, and both faq.md pages deleted, shaded red.](diagrams/04-incremental-reindex.svg)

*The manifest turns a day of edits into a short list of work: two pages embedded, three old chunks deleted.*

<details>
<summary>Show the script's output for the second run</summary>

```text
run 2, the next day:
  skip      refunds.pdf p1, page hash unchanged
  replace   refunds.pdf p2: delete refunds.pdf#p2@d8f24b, embed refunds.pdf#p2@1c9875
  skip      refunds.pdf p3, page hash unchanged
  skip      shipping.html, document hash unchanged
  duplicate shipping_copy.html = shipping.html, not indexed
  embed     warranty.md p1: warranty.md#p1@6dc176
  delete    faq.md p1: faq.md#p1@6446d9
  delete    faq.md p2: faq.md#p2@f8f96d
  pages embedded: 1, replaced: 1, deleted: 2, skipped: 3
```

</details>

Of the five pages now in the corpus, two were embedded: the edited one and the new one. The script compares page 1 with the old page 1, page 2 with the old page 2, and so on. That is fine for an edit.

> **Predict first.** A manual of 200 pages, all different, gets one new page after page 10. How many pages does this method embed?
>
> - **A.** 1
> - **B.** 191
> - **C.** 201

<details>
<summary>Check your prediction</summary>

**B.** Pages 1 to 10 match. The new page is now page 11, the old page 11 has become page 12, and so on to page 201. None of these 191 pages has the text that its number had before. We ran it: 10 skipped, 190 replaced, 1 embedded. To avoid this, look for a page's hash anywhere in the old document, and if it is there, update only the page number.

</details>

### What exactly do you hash?

Suppose a nightly export writes every PDF again with a new creation date. The bytes of each file change and the text does not. Hash the bytes, and you embed the whole corpus every night. Hash the extracted text, and nothing is embedded. The price is that you must parse a file before you can compare it.

Hashes also find exact duplicates for free, as with `shipping_copy.html`. Near-duplicates, such as the sidebars of Section 5, have different hashes, so remove them in the clean stage.

---

## Case file: three answers about a tug

Back to our invented shipyard. The tug *Marten* lies in the dock, and you decide whether the assistant may stay in use. Pages without text now go through OCR. Three things turn up on Friday.

**The hoist.** The assistant says that it was load-tested to 125 tonnes. The mechanic looks at the plate, reads 12.5, and wisely asks. The service record, a scan, says 12.5 as well. The chunk says 125.

> **Case question 1.** Which routine check could find the next error of this kind?
>
> - **A.** A daily list of chunks with little or no text
> - **B.** A spelling check over all extracted text
> - **C.** A sample of numbers, compared with the scanned pages

<details>
<summary>Check your answer</summary>

**C.** OCR dropped a decimal point, so the damage was done at the parse stage. The chunk is full of text, and 125 is a perfectly well-formed number. Of the three, only a comparison with the page can show the error. For figures that people lift loads by, show the scan beside the answer too.

</details>

**The anchor winch.** The index holds two editions of its manual, from 1987 and from 2019, with different greasing intervals. The 2019 file has not changed since 2019. The 1987 edition was scanned last month. The timestamp on each chunk is the date of the file, and the system prompt says that the most recent source wins.

> **Case question 2.** Which interval should a model that follows this rule give?
>
> - **A.** The one from 1987
> - **B.** The one from 2019
> - **C.** Neither, because the rule covers only two versions of one file

<details>
<summary>Check your answer</summary>

**A.** The scan is the newer file, so the older manual wins. The rule is sound, and the date answers the wrong question. For scans, record the date of the edition in a field of its own, and let the rule use that one.

</details>

**The repair.** On Saturday you install a better parser. On a test page it reads 12.5. The ingester compares a hash of each file's bytes with the manifest, and nobody has touched the files.

> **Case question 3.** What does the next nightly run do with the hoist's record?
>
> - **A.** It embeds the corrected text and deletes the old chunk.
> - **B.** It skips the record, and the chunk still says 125.
> - **C.** It embeds the corrected text beside the old chunk.

<details>
<summary>Check your answer</summary>

**B.** The bytes are the same, so the document counts as unchanged, and the new parser never sees it. The improvement reaches only new and edited files. This is why the manifest records the parser's version: a new version should make every document that the old one parsed count as changed.

</details>

<details>
<summary>Close the case</summary>

Until the archive has been parsed again and a sample of its numbers checked, the assistant may point to pages, and nobody lifts or greases by its figures. Then run the whole archive through the new parser once, add the edition date and the parser version, and compare a sample of numbers with the scans for each kind of document. No part of the search had to change for any of this.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. Tuning retrieval before reading the parser's output.
2. Using one code path for every PDF, so that scans arrive empty and columns arrive braided.
3. Letting a table become a stream of words.
4. Embedding menus and footers, or deleting measurements along with them.
5. Leaving out provenance, or recording the date of the scan as the date of the content.
6. Trusting a document parser without a held-out sample.
7. Embedding everything on every change, or never, or without deleting the old chunk.

---

## Further reading

- Smith, R., *["An Overview of the Tesseract OCR Engine"](https://doi.org/10.1109/ICDAR.2007.4376991)* (ICDAR 2007), and the [Tesseract](https://github.com/tesseract-ocr/tesseract) repository: the OCR engine of Section 3.
- [pdfminer.six](https://github.com/pdfminer/pdfminer.six), [pdfplumber](https://github.com/jsvine/pdfplumber) and [PyMuPDF](https://pymupdf.readthedocs.io/): text layers and simple table finders.
- Smock, B., Pesala, R. and Abraham, R., *["PubTables-1M: Towards Comprehensive Table Extraction from Unstructured Documents"](https://arxiv.org/abs/2110.00061)* (CVPR 2022): the dataset and the Table Transformer models of Section 4.
- Barbaresi, A., *["Trafilatura: A Web Scraping Library and Command-Line Tool for Text Discovery and Extraction"](https://aclanthology.org/2021.acl-demo.15/)* (ACL 2021, system demonstrations), with the tool's [documentation](https://trafilatura.readthedocs.io/).
- Mozilla, *["Readability"](https://github.com/mozilla/readability)* (GitHub).
- [Docling](https://github.com/docling-project/docling), [Unstructured](https://docs.unstructured.io/open-source/introduction/overview) and [LlamaParse](https://developers.llamaindex.ai/python/cloud/llamaparse/): the parsers of Section 6.

All documentation was consulted on 23 December 2026.

---

## What to read next

- **[Post 11 - RAG in depth](ctx-011):** takes the clean, dated text of this post through chunking, embedding and indexing into a production pipeline.
- **[Post 19 - Multimodal context: images, PDF pages, and audio](ctx-019):** the other way to send a PDF page, as an image, and when it wins.
