"""What does thinking add to the bill of one hard turn, and to the turns after it?

The script takes the support agent of post 04, whose input stays the same, and gives it 1,000, 4,000
or 16,000 thinking tokens before an answer of 1,500. It prices each version. Then it shows two later
effects: what a changed effort level can do to a cached conversation, and how old thinking piles up in
the history.

In the output, look at the two dollar columns of the table: the input does not move, and the output
does. Then look at turn 5, where most of the input is old thinking.

All token counts are invented examples. Anthropic publishes no thinking counts per effort level, and a
real request reports its own in the usage block. No model is called.
"""

# Claude Opus 5.6, dollars per million tokens, from Anthropic's "Pricing" page, consulted 23 December
# 2026. A cache read costs 0.05 times the input price, and a five-minute cache write 1.25 times.
RATE = {"input": 4.00, "output": 20.00}
CACHE_READ = 0.05
CACHE_WRITE_5M = 1.25

# The input of one turn: post 04's agent, layer by layer (illustrative token counts).
LAYERS = [
    ("01 System prompt", 3000),
    ("02 Tools and MCP descriptions", 1600),
    ("03 Memory and state", 1200),
    ("04 Retrieved chunks", 2500),
    ("05 Conversation history", 2000),
    ("06 User instruction", 200),
]
PREFIX = sum(t for name, t in LAYERS if name[:2] in ("01", "02"))  # the stable prefix, read from the cache
REST = sum(t for _, t in LAYERS) - PREFIX

# The output of one hard turn. The thinking counts are illustrative, because a level has no fixed count.
# The answer keeps one length, so that only the thinking line moves.
ANSWER = 1500
THINKING = {"low": 1000, "medium": 4000, "high": 16000}

# A long conversation whose earlier messages are cached behind the prefix (illustrative).
LONG_HISTORY = 40000


def turn_cost(thinking, answer, prefix_mode="read"):
    """Dollar cost of one turn, split into input and output.

    Thinking tokens are billed as output tokens, at the output rate, like the answer.
    prefix_mode: "read" (warm cache) or "write" (the prefix is written again).
    """
    factor = {"read": CACHE_READ, "write": CACHE_WRITE_5M}[prefix_mode]
    cost_in = (PREFIX * factor + REST) * RATE["input"] / 1e6
    cost_out = (thinking + answer) * RATE["output"] / 1e6
    return {"input": cost_in, "output": cost_out, "total": cost_in + cost_out}


def history_after(turns, thinking, answer, keep_thinking=True):
    """Input tokens of turn number `turns` when every earlier turn stays in the history.

    keep_thinking=True: earlier turns' thinking blocks stay in context and count as input
    (the default on Claude Opus 5.6); False: the application leaves them out, and only the answers remain.
    Memory and chunks stay the same in every turn. A change in front of old thinking blocks makes them invalid.
    """
    carried = answer + (thinking if keep_thinking else 0)
    return PREFIX + REST + (turns - 1) * carried


def cached_part(history, history_mode="read"):
    """Dollar cost of the cached prefix, which is read, and of a history that is read or written again."""
    factor = {"read": CACHE_READ, "write": CACHE_WRITE_5M}[history_mode]
    return (PREFIX * CACHE_READ + history * factor) * RATE["input"] / 1e6


def main():
    print("one hard turn on Claude Opus 5.6, illustrative token counts")
    print(f"input: layers 01-06 = {PREFIX + REST} tokens (prefix 01-02: {PREFIX}, read from the cache)")
    print()
    print("effort  thinking  answer  output  thinking share  input $  output $  total $")
    for level, thinking in THINKING.items():
        c = turn_cost(thinking, ANSWER)
        out = thinking + ANSWER
        print(f"{level:<7}{thinking:>9}{ANSWER:>8}{out:>8}{thinking / out:>15.1%}"
              f"{c['input']:>9.5f}{c['output']:>10.5f}{c['total']:>9.5f}")
    print()
    hi = THINKING["high"]
    lo = turn_cost(THINKING["low"], ANSWER)["total"]
    print(f"high against low effort: {turn_cost(hi, ANSWER)['total'] / lo:.2f} times the cost of the turn")
    print(f"high effort, thinking against the whole input: {hi} against {PREFIX + REST} tokens")
    print()
    print(f"cached input of a conversation with {LONG_HISTORY} tokens of history")
    print(f"  effort level unchanged, all of it read:            {cached_part(LONG_HISTORY):.5f}")
    print(f"  level changed, history written again:              {cached_part(LONG_HISTORY, 'write'):.5f}")
    print()
    print("input tokens of turn 5 at high effort, earlier turns kept in the history")
    kept = history_after(5, hi, ANSWER, keep_thinking=True)
    dropped = history_after(5, hi, ANSWER, keep_thinking=False)
    print(f"  thinking blocks kept: {kept}; left out: {dropped}; difference {kept - dropped}")
    old = (kept - dropped) * RATE["input"] / 1e6
    print(f"  the old thinking costs {old:.5f} at the full input price, {old * CACHE_READ:.5f} read from the cache")


if __name__ == "__main__":
    main()
