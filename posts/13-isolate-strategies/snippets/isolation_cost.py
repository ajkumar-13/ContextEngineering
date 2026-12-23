"""Does splitting work over several agents save money?

The script prices two jobs, each done by one agent and by an orchestrator with five workers. In the first
job, every document is pasted into the prompt and answered in one go. In the second, the agents work in a
loop: they call tools, and every call reads the whole window again.

In the output, compare the two designs within each job. The split is dearer for the one-shot job and much
cheaper for the loop. Then look at the last block, where prompt caching makes reading again cheap: the
advantage of the split is gone, and it comes back only with more pieces of work.

All token sizes are invented examples. Thinking, which Claude Sonnet 5.6 bills as output, is left out. No
model is called.
"""

# Dollars per million tokens for Claude Sonnet 5.6, from Anthropic's "Pricing" page, consulted 23 December
# 2026. Writing to the five-minute cache costs 1.25 times the input price, and reading from it 0.05 times.
IN_RATE, OUT_RATE = 2.00, 10.00
CACHE_WRITE, CACHE_READ = 1.25, 0.05

N = 5  # independent pieces of work, one per worker
PREAMBLE = 2_000  # system prompt and tool list that every window starts with


def loop(prefix, steps, step_out, result, final_out):
    """Input and output tokens of one agent loop that re-reads its whole window on every call.

    The window starts at prefix tokens. Each of the steps is a model call that writes a step_out-token
    tool call and gets back a result-token tool result; one last call writes final_out tokens.
    """
    calls = steps + 1
    tokens_in = sum(prefix + c * (step_out + result) for c in range(calls))
    tokens_out = steps * step_out + final_out
    return tokens_in, tokens_out


def dollars(tokens_in, tokens_out):
    return (tokens_in * IN_RATE + tokens_out * OUT_RATE) / 1_000_000


def cached_dollars(prefix, steps, step_out, result, final_out, shared=0):
    """The same loop with prompt caching: every token is written to the cache once and then read back.

    shared is the part of the prefix that another agent has already written, so that this one only reads it.
    """
    tokens_in, tokens_out = loop(prefix, steps, step_out, result, final_out)
    written = prefix + steps * (step_out + result) - shared  # the window at the last call holds each token once
    read = tokens_in - written
    return dollars(written * CACHE_WRITE + read * CACHE_READ, tokens_out)


def add(*parts):
    return tuple(map(sum, zip(*parts)))


# Job 1, one shot: each piece is an 8,000-token document pasted into the prompt; no tool calls.
# One agent reads all five at once; five workers read one each, and a merge call reads their answers.
one_shot = {
    "one agent": loop(PREAMBLE + N * 8_000, 0, 0, 0, 1_000),
    "orchestrator and workers": add(*[loop(PREAMBLE + 8_000, 0, 0, 0, 1_000)] * N,
                                    loop(PREAMBLE + N * 1_000, 0, 0, 0, 1_000)),
}

# Job 2, an agent loop: each piece needs 4 tool calls (100 tokens each) that return 2,000 tokens each.
# One agent does all 20 calls in one window; each worker does its 4 in its own window and returns a
# 300-token result; the orchestrator's own loop makes 5 delegate calls and gets 5 results back.
SINGLE = (PREAMBLE, N * 4, 100, 2_000, 1_000)
WORKER = (PREAMBLE, 4, 100, 2_000, 300)
ORCHESTRATOR = (PREAMBLE, N, 100, 300, 1_000)
looped = {
    "one agent": loop(*SINGLE),
    "orchestrator and workers": add(*[loop(*WORKER)] * N, loop(*ORCHESTRATOR)),
}

# The same loop with caching. In the last design the workers have the same preamble, and the first one
# starts ahead of the others, so four of them can read it from the cache.
looped_cached = {
    "one agent": cached_dollars(*SINGLE),
    "orchestrator and workers": N * cached_dollars(*WORKER) + cached_dollars(*ORCHESTRATOR),
    "workers share a preamble": (cached_dollars(*WORKER) + (N - 1) * cached_dollars(*WORKER, shared=PREAMBLE)
                                 + cached_dollars(*ORCHESTRATOR)),
}


def cached_by_pieces(n):
    """Dollars of both designs, cached, for n pieces of work instead of five; no shared preamble."""
    prefix, steps, step_out, result, final_out = WORKER
    split = n * cached_dollars(*WORKER) + cached_dollars(PREAMBLE, n, 100, 300, 1_000)
    return cached_dollars(prefix, n * steps, step_out, result, 1_000), split


if __name__ == "__main__":
    for title, case in (("one shot", one_shot), ("agent loop", looped)):
        print(title)
        for design, (t_in, t_out) in case.items():
            print(f"  {design:25} {t_in:>6} in {t_out:>5} out  {dollars(t_in, t_out):.4f} dollars")
    print("agent loop, with prompt caching")
    for design, cost in looped_cached.items():
        print(f"  {design:25} {cost:.4f} dollars")
    print("the same, by pieces of work     one agent  split")
    for n in (7, 8, 20):
        one, split = cached_by_pieces(n)
        print(f"  {n:>2} pieces {one:27.4f} {split:7.4f}")
