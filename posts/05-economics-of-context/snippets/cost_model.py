"""What does one call of a support agent cost, and what does prompt caching change?

The script prices the same call on three models in three ways: without caching, when it writes the
repeated start of the prompt (the prefix) to the cache, and when it reads that prefix back. Then it
scales the call to a day of traffic, follows the cost of the prefix over five calls, and compares a
short prompt with a long answer against a long prompt with a short answer.

In the output, look at the last column of the first table: the saving is a little smaller on the model
with the smaller cache discount. Then look at the row "lapsed", where the cache expires between calls
and costs more than no caching.

The token counts are invented examples. The prices are Anthropic's, with the source beside each. No
model is called.
"""

# Dollars per million tokens, from Anthropic's "Pricing" page, consulted 23 December 2026. A cache read
# is billed at a fraction of the input price, and that fraction differs between models. The Haiku rates
# hold for prompts of up to 100,000 tokens; longer prompts cost five times as much.
RATES = {
    "Claude Opus 5.6": {"input": 4.00, "output": 20.00, "cache_read": 0.05},
    "Claude Sonnet 5.6": {"input": 2.00, "output": 10.00, "cache_read": 0.05},
    "Claude Haiku 5.5": {"input": 0.10, "output": 0.50, "cache_read": 0.1},
}

# Cache writes as multiples of the input price, from Anthropic's "Prompt caching" page, consulted 23
# December 2026: 1.25x if the entry lives five minutes, 2x if it lives one hour.
CACHE_WRITE_5M = 1.25
CACHE_WRITE_1H = 2.0

# One call of the customer-support agent from post 04: layer number, name, tokens (illustrative).
LAYERS = [
    (1, "System prompt", 3000),
    (2, "Tools and MCP descriptions", 1600),
    (3, "Memory and state", 1200),
    (4, "Retrieved chunks", 2500),
    (5, "Conversation history", 2000),
    (6, "User instruction", 200),
]
OUTPUT_TOKENS = 400
PREFIX = sum(t for n, _, t in LAYERS if n <= 2)  # layers 01 and 02: the same on every call
REST = sum(t for n, _, t in LAYERS if n >= 3)  # layers 03 to 06: new on every call


def call_cost(rate, prefix, rest, output, prefix_mode="none"):
    """Dollar cost of one call, split into its parts.

    rate: {"input": $/M, "output": $/M, "cache_read": fraction of the input price};
    prefix: tokens of the cacheable prefix; rest: input tokens after it;
    prefix_mode: "none" (no caching), "write" (a five-minute cache write) or
    "read" (a cache hit).
    """
    factor = {"none": 1.0, "write": CACHE_WRITE_5M, "read": rate["cache_read"]}[prefix_mode]
    parts = {
        "prefix": prefix * rate["input"] * factor / 1e6,
        "rest": rest * rate["input"] / 1e6,
        "output": output * rate["output"] / 1e6,
    }
    parts["total"] = sum(parts.values())
    return parts


def prefix_cost_over_calls(rate, prefix, calls, write, lapsed=False):
    """Cumulative cost of the prefix alone over a run of calls: one write, then reads.

    write is the write multiplier (CACHE_WRITE_5M or CACHE_WRITE_1H), or None for no caching;
    lapsed=True means the cache expires between calls, so every call writes it again.
    """
    full = prefix * rate["input"] / 1e6
    if write is None:
        return [full * n for n in range(1, calls + 1)]
    if lapsed:
        return [full * write * n for n in range(1, calls + 1)]
    return [full * (write + rate["cache_read"] * (n - 1)) for n in range(1, calls + 1)]


def main():
    print(f"input per call: {PREFIX + REST} tokens "
          f"(prefix 01-02: {PREFIX}, layers 03-06: {REST}); output: {OUTPUT_TOKENS}")
    print()
    print("cost of one call, dollars")
    print(f"{'model':<18} {'no caching':>11} {'cache write':>12} {'cache read':>11} {'saving':>7}")
    for model, rate in RATES.items():
        none, write, read = (call_cost(rate, PREFIX, REST, OUTPUT_TOKENS, m)["total"]
                             for m in ("none", "write", "read"))
        print(f"{model:<18} {none:>11.6f} {write:>12.6f} {read:>11.6f} {1 - read / none:>7.1%}")
    print()

    sonnet = RATES["Claude Sonnet 5.6"]
    for mode in ("none", "write", "read"):
        p = call_cost(sonnet, PREFIX, REST, OUTPUT_TOKENS, mode)
        print(f"Sonnet 5.6, {mode:<5}: prefix {p['prefix']:.5f} + layers 03-06 {p['rest']:.5f}"
              f" + output {p['output']:.5f} = {p['total']:.5f}")
    print(f"cache-hit rate of a warm call: {PREFIX} / {PREFIX + REST} = {PREFIX / (PREFIX + REST):.1%}")
    print()

    calls = 10_000 * 4 * 5  # conversations a day x turns each x model calls per turn
    none = call_cost(sonnet, PREFIX, REST, OUTPUT_TOKENS, "none")["total"]
    first = call_cost(sonnet, PREFIX, REST, OUTPUT_TOKENS, "write")["total"]
    read = call_cost(sonnet, PREFIX, REST, OUTPUT_TOKENS, "read")["total"]
    cached_day = first + (calls - 1) * read  # one write, then every call reads the warm prefix
    print(f"Sonnet 5.6, {calls} calls a day: no caching {none * calls:.2f}, "
          f"cached {cached_day:.2f}, difference {none * calls - cached_day:.2f}")
    print()

    print("Sonnet 5.6, cumulative prefix cost over calls 1 to 5, dollars")
    for label, write, lapsed in (("no caching", None, False), ("5-minute", CACHE_WRITE_5M, False),
                                 ("1-hour", CACHE_WRITE_1H, False), ("lapsed", CACHE_WRITE_5M, True)):
        run = prefix_cost_over_calls(sonnet, PREFIX, 5, write, lapsed)
        print(f"  {label:<10} " + "  ".join(f"{v:.5f}" for v in run))
    print()

    for tokens_in, tokens_out in ((2000, 2500), (12000, 200)):
        p = call_cost(sonnet, 0, tokens_in, tokens_out)
        print(f"Sonnet 5.6, {tokens_in} in + {tokens_out} out: "
              f"{p['rest']:.5f} + {p['output']:.5f} = {p['total']:.5f}")


if __name__ == "__main__":
    main()
