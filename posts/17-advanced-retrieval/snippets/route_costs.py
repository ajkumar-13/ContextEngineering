"""What does each retrieval route cost, before the first question and on every question?

The script prices five ways to fetch an answer: hybrid RAG, a whole document in the prompt, text-to-SQL,
a graph of relations, and an index with one vector per token. Nothing is built and no model is called. It
is the kind of estimate that you can make before you decide.

In the output, compare "read" with "hybrid RAG": from the cache, a whole contract costs less than five
fresh chunks. Then look at the two lines per session. Because the first call pays for the cache write, the
totals meet only at question 40.

Only the retrieved material and the calls that a route adds are priced. The rest of the prompt, the
answer, the model's thinking, embedding, re-ranking, servers and community summaries are left out. Sizes
marked ILLUSTRATIVE are round numbers chosen for the arithmetic, and not measurements.
"""
import math

# Claude Sonnet 5.6, from Anthropic's "Pricing" page, consulted 23 December 2026.
IN, OUT = 2.00, 10.00                 # dollars per million input and output tokens
WRITE, READ = 1.25, 0.05              # a five-minute cache write and a cache read, times the input price

# Bytes per token vector, from Santhanam et al. (2022): 128 dimensions at 16 bits for ColBERT, and
# ColBERTv2's compressed form with 2 bits per dimension.
COLBERT_BYTES, COLBERT_V2_BYTES = 256, 36

CHUNK = 400                           # ILLUSTRATIVE: tokens per chunk
TOP_K = 5                             # ILLUSTRATIVE: chunks packed per question
PAGES, PER_PAGE = 50, 500             # ILLUSTRATIVE: a 50-page contract at 500 tokens a page
SESSIONS = (10, 40)                   # ILLUSTRATIVE: questions asked about one contract
CORPUS = 1_000_000                    # ILLUSTRATIVE: corpus size in tokens
DENSE_DIM, DENSE_BYTES = 768, 4       # ILLUSTRATIVE: one 768-dimension float32 vector per chunk
G_CHUNK, G_OVERLAP = 600, 100         # the chunking of Edge et al. (2024)
EXTRACT_PROMPT, EXTRACT_OUT = 1_000, 300   # ILLUSTRATIVE: extraction prompt and output per chunk
TABLES, PER_TABLE = 500, 60           # ILLUSTRATIVE: a 500-table warehouse, 60 tokens per description
SCHEMA = 1_500                        # ILLUSTRATIVE: the retrieved part of the schema
SQL_IN, SQL_OUT = SCHEMA + 650, 150   # ILLUSTRATIVE: schema, 600 tokens of examples, a 50-token question


def dollars(tokens_in, tokens_out=0, factor=1.0):
    """Price of one call. The factor is the cache multiplier on the input price."""
    return tokens_in * IN * factor / 1e6 + tokens_out * OUT / 1e6


def session_cost(questions, doc=PAGES * PER_PAGE):
    """Cost of a session about one document: five fresh chunks, uncached document, cached document.

    The cached document is written on the first call and read on every later one, which holds only if no
    pause is longer than the cache lifetime of five minutes.
    """
    return (questions * dollars(TOP_K * CHUNK), questions * dollars(doc),
            dollars(doc, factor=WRITE) + (questions - 1) * dollars(doc, factor=READ))


if __name__ == "__main__":
    rag = dollars(TOP_K * CHUNK)
    doc = PAGES * PER_PAGE
    uncached, write, read = dollars(doc), dollars(doc, factor=WRITE), dollars(doc, factor=READ)
    sql, schema = dollars(SQL_IN, SQL_OUT), TABLES * PER_TABLE
    print("dollars per question, retrieved material only (Claude Sonnet 5.6, 23 December 2026)")
    print(f"  hybrid RAG     {TOP_K * CHUNK:,} tokens        {rag:.5f}")
    print(f"  long context   {doc:,} tokens       uncached {uncached:.5f}, write {write:.5f}, read {read:.5f}")
    print(f"  text-to-SQL    one call {sql:.5f}, with a repair {2 * sql:.5f}")
    # The whole schema is the same on every call, so it can be cached like a document.
    print(f"  full schema    {schema:,} tokens       uncached {dollars(schema):.5f}, "
          f"read {dollars(schema, factor=READ):.5f}; retrieved schema {dollars(SCHEMA):.5f}")

    print("dollars per session, one contract")
    for n in SESSIONS:
        chunks_n, uncached_n, cached_n = session_cost(n)
        print(f"  {n} questions   RAG {chunks_n:.5f}; long context uncached {uncached_n:.5f}, cached {cached_n:.5f}")

    # GraphRAG: one model call per chunk. Overlapping chunks advance by 500 tokens.
    chunks = math.ceil((CORPUS - G_CHUNK) / (G_CHUNK - G_OVERLAP)) + 1
    build = chunks * dollars(G_CHUNK + EXTRACT_PROMPT, EXTRACT_OUT)
    # Index sizes: one vector per chunk against one vector per token.
    single = (CORPUS // CHUNK) * DENSE_DIM * DENSE_BYTES
    colbert, colbert_v2 = CORPUS * COLBERT_BYTES, CORPUS * COLBERT_V2_BYTES
    print(f"offline, {CORPUS:,}-token corpus")
    print(f"  GraphRAG       {chunks:,} extraction calls, {build:.2f} dollars (summaries and thinking not included)")
    print(f"  index          per chunk {single / 1e6:.2f} MB; per token: ColBERT {colbert / 1e6:.0f} MB "
          f"({colbert / single:.1f} times), ColBERTv2 {colbert_v2 / 1e6:.0f} MB ({colbert_v2 / single:.1f} times)")
