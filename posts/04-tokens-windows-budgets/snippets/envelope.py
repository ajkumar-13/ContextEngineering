"""Size a customer-support agent on an envelope: its tokens, its dollars and its seconds.

The script starts from the tokens of each layer of one call. It checks every layer's share against a
default band, prices the call for a day of traffic, and estimates how long the call takes.

In the output, look first at the layers marked "outside". Then compare the four prices per call: caching
the repeated start of the prompt takes about a third off, and sending the simple calls to a cheaper model
takes off more than half of what is left. In the last table, look at which part of the call takes longer.

The token counts, the traffic and the latency rates are invented examples. The prices are Anthropic's,
with the source beside them. No model is called.
"""

# Tokens in each layer of one call (illustrative), in the layer order of this series.
LAYERS = {
    "01 System prompt": 3000,
    "02 Tools and MCP descriptions": 1600,
    "03 Memory and state": 1200,
    "04 Retrieved chunks": 2500,
    "05 Conversation history": 2000,
    "06 User instruction": 200,
}
OUT_TOKENS = 400
PREFIX = 3000 + 1600  # layers 01 and 02, identical on every call

# Dollars per million tokens, from Anthropic's "Pricing" page, consulted 23 December 2026. A cache read is
# billed at a fraction of the input price, and that fraction differs between models. The Haiku rates hold
# for prompts of up to 100,000 tokens; longer prompts cost five times as much.
SONNET = {"price_in": 2.00, "price_out": 10.00, "cache_read": 0.05}
HAIKU = {"price_in": 0.10, "price_out": 0.50, "cache_read": 0.10}

CALLS_PER_DAY = 10_000 * 4 * 5  # conversations x turns x calls per turn (illustrative)
CHEAP_SHARE = 0.60  # share of calls simple enough for the cheap tier (illustrative)

# A starting share of the input for each layer, in percent: (lowest, highest). Illustrative defaults.
DEFAULT_SHARES = {
    "01 System prompt": (5, 15),
    "02 Tools and MCP descriptions": (5, 15),
    "03 Memory and state": (5, 10),
    "04 Retrieved chunks": (20, 40),
    "05 Conversation history": (10, 30),
    "06 User instruction": (1, 5),
}

# Illustrative latency rates in milliseconds per token: (prefill, decode). Prefill reads the prompt,
# decode writes the answer.
LATENCY_MS = {"cheap": (0.1, 8.0), "mid": (0.2, 16.0), "frontier": (0.4, 32.0)}


def call_cost(layers, price_in, price_out, cache_read, out_tokens,
              cached_prefix=0):
    """Cost of one LLM call in dollars.
    layers: {name: input_tokens}; price_* in $ per 1M tokens;
    cached_prefix: leading tokens billed at cache_read x price_in."""
    total_in = sum(layers.values())
    billable_in = total_in - cached_prefix
    return (cached_prefix / 1e6 * price_in * cache_read
            + billable_in / 1e6 * price_in
            + out_tokens / 1e6 * price_out)


def wall_time(in_tokens, out_tokens, prefill_ms, decode_ms):
    """Seconds for one call: prefill of the whole prompt, then one decode step per output token."""
    return (in_tokens * prefill_ms + out_tokens * decode_ms) / 1000


def main() -> None:
    total_in = sum(LAYERS.values())
    print("layer                            tokens  share  default")
    for name, n in LAYERS.items():
        lo, hi = DEFAULT_SHARES[name]
        share = 100 * n / total_in
        flag = "" if lo <= share <= hi else "  outside"
        print(f"  {name:30} {n:6d}  {share:4.1f}%  {lo}-{hi}%{flag}")
    print(f"  {'input total':30} {total_in:6d}")
    print(f"  {'output':30} {OUT_TOKENS:6d}")

    per_call = call_cost(LAYERS, **SONNET, out_tokens=OUT_TOKENS)
    cached = call_cost(LAYERS, **SONNET, out_tokens=OUT_TOKENS, cached_prefix=PREFIX)
    cheap = call_cost(LAYERS, **HAIKU, out_tokens=OUT_TOKENS, cached_prefix=PREFIX)
    routed = (1 - CHEAP_SHARE) * cached + CHEAP_SHARE * cheap

    print(f"\ncalls per day: {CALLS_PER_DAY}")
    print("                         per call    per day   per 30 days")
    for label, c in [("uncached, Sonnet 5.6", per_call), ("cached prefix", cached),
                     ("cached, Haiku 5.5", cheap), ("routed 60% to Haiku", routed)]:
        print(f"  {label:22} {c:9.6f} {c * CALLS_PER_DAY:10.2f} {c * CALLS_PER_DAY * 30:12.2f}")
    print(f"\ncaching saves {100 * (1 - cached / per_call):.1f}% of the uncached bill")
    print(f"caching plus routing is {per_call / routed:.2f} times cheaper than the uncached bill")

    print(f"\nlatency of one call ({total_in} in, {OUT_TOKENS} out), illustrative rates:")
    print("  class      prefill ms/tok  decode ms/tok  prefill s  decode s  total s")
    for cls, (p, d) in LATENCY_MS.items():
        t_pre, t_dec = total_in * p / 1000, OUT_TOKENS * d / 1000
        print(f"  {cls:9} {p:14.1f} {d:14.1f} {t_pre:10.2f} {t_dec:9.2f} {wall_time(total_in, OUT_TOKENS, p, d):8.2f}")
    p, d = LATENCY_MS["mid"]
    print(f"  prefill and decode take equal time when the prompt is {d / p:.0f} times the output")


if __name__ == "__main__":
    main()
