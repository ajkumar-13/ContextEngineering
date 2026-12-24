"""What one workload costs in a day, and how long its first token waits: a loaded corpus against retrieval (RAG).

A thousand questions a day go to a corpus of 200,000 tokens. The script prices three designs: send the whole corpus
with every question, retrieve a few chunks, or mix the two. In the output, look at three things:
  - what the cache does to the price of a whole-corpus call;
  - the corpus size at which a cached load and a RAG call cost the same;
  - what happens to a cached load when its questions come rarely.

The prices are those of Claude Opus 5.6, from Anthropic's "Pricing" page (consulted 24 December 2026). The page
charges the same rate per token across the whole window of this model. Every value marked ILLUSTRATIVE is a round
number that we chose for the arithmetic, and not a measurement.
"""
IN, OUT = 4.00, 20.00             # dollars per million tokens, Claude Opus 5.6
WRITE, WRITE_1H, READ = 1.25, 2.00, 0.05   # cache prices, as multiples of the input price
OLD_IN, OLD_READ = 5.00, 0.10     # Claude Opus 4.6, for comparison: input price and cache read
WINDOW = 1_000_000                # context window in tokens

RESERVE = 0.30                    # ILLUSTRATIVE: share of the window kept for prompt, history and output
CORPUS = 200_000                  # ILLUSTRATIVE: corpus tokens, sent whole on the long-context route
QUESTION, ANSWER = 100, 500       # ILLUSTRATIVE: tokens of the question and of the answer, thinking included
RAG_IN = 5_000                    # ILLUSTRATIVE: input tokens of a RAG call (system prompt, chunks, question)
RETRIEVAL = 0.001                 # ILLUSTRATIVE: dollars per query for the embedding call and the reranker
QUERIES = 1_000                   # ILLUSTRATIVE: queries a day
WRITES = 10                       # ILLUSTRATIVE: cache writes a day, one after each quiet spell over five minutes
LONG_SHARE = 0.10                 # ILLUSTRATIVE: share of queries that the hybrid sends to the long-context route
PREFILL_MS, DECODE_MS = 0.4, 32.0  # ILLUSTRATIVE: post 04's milliseconds per token for a frontier model


def dollars(tokens, rate, factor=1.0):
    return tokens * rate * factor / 1e6


def long_call(cache):
    """One whole-corpus call, split into the corpus and the rest (question and answer).

    cache: "none" sends the corpus at full price, "write" stores it for five minutes, "read" finds it stored.
    """
    factor = {"none": 1.0, "write": WRITE, "read": READ}[cache]
    corpus = dollars(CORPUS, IN, factor)
    rest = dollars(QUESTION, IN) + dollars(ANSWER, OUT)
    return corpus, rest


def rag_call():
    return dollars(RAG_IN, IN) + dollars(ANSWER, OUT) + RETRIEVAL


def day(queries, writes):
    """A day on the cached long-context route: what is paid in full (writes, questions, answers), and what is read."""
    w_corpus, rest = long_call("write")
    r_corpus, _ = long_call("read")
    full = writes * w_corpus + queries * rest
    cached = (queries - writes) * r_corpus
    return full, cached


def break_even(price_in, read, writes=0):
    """The corpus size in tokens at which the cached route and RAG cost the same over the day.

    The answer costs the same on both routes, so only the input and the retrieval count.
    """
    rag = QUERIES * (dollars(RAG_IN - QUESTION, price_in) + RETRIEVAL)
    per_token = (writes * WRITE + (QUERIES - writes) * read) * price_in / 1e6
    return rag / per_token


if __name__ == "__main__":
    print(f"room for a corpus in a {WINDOW:,}-token window with a {RESERVE:.0%} reserve: "
          f"{round(WINDOW * (1 - RESERVE)):,} tokens")
    print(f"one full window of input: {dollars(WINDOW, IN):.2f} dollars, or {dollars(WINDOW, IN, READ):.2f} from the cache")
    print()
    print(f"per query, Claude Opus 5.6, {CORPUS:,}-token corpus, illustrative sizes")
    for cache in ("none", "write", "read"):
        corpus, rest = long_call(cache)
        print(f"  long context, {cache:<5}  corpus {corpus:.4f} + rest {rest:.4f} = {corpus + rest:.4f}")
    print(f"  RAG                  {RAG_IN:,} in + {ANSWER} out + retrieval {RETRIEVAL} = {rag_call():.4f}")
    print()

    uncached = QUERIES * sum(long_call("none"))
    full, cached = day(QUERIES, WRITES)
    long_n = round(QUERIES * LONG_SHARE)
    h_full, h_cached = day(long_n, WRITES)
    h_rag = (QUERIES - long_n) * rag_call()
    rag = QUERIES * rag_call()
    print(f"per day, {QUERIES:,} queries, {WRITES} cache writes a day")
    print(f"  long context, uncached  {uncached:8.2f}")
    print(f"  long context, cached    {full + cached:8.2f}   (paid in full {full:.2f}, read from cache {cached:.2f})")
    print(f"  hybrid, {LONG_SHARE:.0%} long        {h_full + h_cached + h_rag:8.2f}   "
          f"(long {h_full + h_cached:.2f}: in full {h_full:.2f}, cache {h_cached:.2f}; RAG {h_rag:.2f})")
    print(f"  RAG                     {rag:8.2f}")
    print(f"  against RAG: uncached {uncached / rag:.1f} times, cached {(full + cached) / rag:.1f} times, "
          f"hybrid {(h_full + h_cached + h_rag) / rag:.1f} times")
    print()

    print("corpus size at which a cached load costs as much as RAG, in tokens")
    for name, price, read in (("Opus 5.6", IN, READ), ("Opus 4.6", OLD_IN, OLD_READ)):
        print(f"  {name}: {break_even(price, read):,.0f} if every call is a read, "
              f"{break_even(price, read, WRITES):,.0f} with {WRITES} writes a day")
    print()

    # One query every 14.4 minutes: a five-minute entry is always gone, a one-hour entry is renewed by each read.
    rest = long_n * long_call("none")[1]
    hour = dollars(CORPUS, IN, WRITE_1H) + (long_n - 1) * dollars(CORPUS, IN, READ)
    print(f"the long route alone, {long_n} queries spread evenly over 24 hours, {24 * 60 / long_n:.1f} minutes apart")
    print(f"  uncached {long_n * sum(long_call('none')):.2f}, five-minute cache {long_n * sum(long_call('write')):.2f}, "
          f"one-hour cache {hour + rest:.2f}")
    print()

    print(f"prefill before the first token, uncached, at {PREFILL_MS} ms a token (illustrative)")
    print(f"  long context  {(CORPUS + QUESTION) * PREFILL_MS / 1000:6.2f} s")
    print(f"  RAG           {RAG_IN * PREFILL_MS / 1000:6.2f} s")
    print(f"  decode of the {ANSWER}-token answer, either route: {ANSWER * DECODE_MS / 1000:.2f} s")
