"""When does a long session have to be compressed, and how often does it need a summary?

The script replays one agent session of 110 turns under three policies: no compression, summaries
only, and two triggers, where old tool results are cleared first. For each policy it prints the turn
at which the input passes its budget, the number of passes that clear tool results, and the turns at
which a summary was needed.

In the output, compare the number of summaries of the last two policies. Then look at the first pass
that missed its 60 percent target: from there on, too few old tool results are left to clear. The last
lines price the input of each policy: the one with the fewest summaries is not the cheapest.

All sizes, both triggers and the budget are invented for the example. No model is called. A summary
is only a number of tokens here, so the script cannot say which facts it would lose.
"""

WINDOW = 1_000_000         # Claude Sonnet 5.6, Anthropic's models page, consulted 23 December 2026
OUTPUT_RESERVE = 20_000    # tokens kept free for the answer, as in post 04
BUDGET = 180_000           # the input tokens that we choose to spend per call; the triggers are shares of it
assert BUDGET <= WINDOW - OUTPUT_RESERVE

SOFT, HARD, SOFT_TARGET = 0.80, 0.95, 0.60   # the policy of Section 9: illustrative values, not measured ones

# The session. Layers 01 to 04 have the sizes of the support agent in post 04. Every turn adds a user
# message, a reply and one tool result to layer 05, conversation history.
PREFIX = 4_600             # layers 01 and 02, sent unchanged on every call
INJECTION = 3_700          # layers 03 and 04, replaced on every call, so they do not pile up
MESSAGES = 1_400           # one user message and the agent's reply, per turn
TOOL_SIZES = [6_000, 1_500, 9_000, 800, 3_500]   # tool results, repeating in this order
TURNS = 110

STUB = 60                  # what remains of a cleared tool result: a one-line note
KEEP_RECENT = 3            # the last three turns are never cleared or summarised
SUMMARY = 3_000            # the running summary that replaces the older turns at the hard trigger

# Claude Sonnet 5.6, dollars per token (Anthropic's pricing page, consulted 23 December 2026)
INPUT, CACHE_WRITE, CACHE_READ, OUTPUT = 2 / 1e6, 2.5 / 1e6, 0.1 / 1e6, 10 / 1e6
CALLS = 5                  # model calls per turn, as in post 05


def run(policy, trace=None, states=None):
    """Replay the session. policy is "none", "summarise-only" or "two-trigger".

    Returns one row per turn: (turn, usage before compression, usage after, event). Usage is a share of
    the budget. If a list is passed as trace, it receives (turn, split before, split after) for every
    turn with an event. A split divides the input tokens into four parts: layers 01 and 02; layers 03
    and 04; the messages, summary and notes of layer 05; and its tool results that are still verbatim.
    If a list is passed as states, it receives the cached blocks of every turn, in order, as (name, tokens).
    """
    turns, summary, rows = [], 0, []
    for t in range(1, TURNS + 1):
        turns.append({"messages": MESSAGES, "tool": TOOL_SIZES[(t - 1) % len(TOOL_SIZES)]})

        def usage():
            history = summary + sum(x["messages"] + x["tool"] for x in turns)
            return (PREFIX + INJECTION + history) / BUDGET

        def split():
            tools = sum(x["tool"] for x in turns if x["tool"] > STUB)
            rest = summary + sum(x["messages"] + x["tool"] for x in turns) - tools
            return (PREFIX, INJECTION, rest, tools)

        before, event, split_before = usage(), "", split()
        if policy != "none" and before >= HARD:
            # hard trigger: a summary replaces everything but the recent turns (in real life, one model call)
            turns, summary, event = turns[-KEEP_RECENT:], SUMMARY, "hard"
        elif policy == "two-trigger" and before >= SOFT:
            # soft trigger: clear old tool results, oldest first, until usage is under the target
            for x in turns[:-KEEP_RECENT]:
                if usage() < SOFT_TARGET:
                    break
                if x["tool"] > STUB:
                    x["tool"], event = STUB, "soft"
        rows.append((t, before, usage(), event))
        if event and trace is not None:
            trace.append((t, split_before, split()))
        if states is not None:
            first = t - len(turns) + 1
            blocks = [("prefix", PREFIX), (f"summary before turn {first}", summary)]
            for i, x in enumerate(turns, start=first):
                blocks += [(f"messages {i}", x["messages"]), (f"tool {i}", x["tool"])]
            states.append(blocks)
    return rows


def session_cost(policy, reuse=True):
    """Dollars for the input of the whole session with a warm cache, and for writing the summaries.

    The first call of a turn reads the blocks that did not change and writes the rest; the other calls read
    everything. With reuse=False, a pass makes the whole history unreadable, also the part before its first
    change. A summary call reads the cached history. Ordinary answers and all thinking are left out.
    """
    states, cached, dollars = [], [], 0.0
    rows = run(policy, states=states)
    for blocks, (_, before, _, event) in zip(states, rows):
        if event == "hard":
            dollars += (before * BUDGET - INJECTION) * CACHE_READ + SUMMARY * OUTPUT
        same = 0
        while same < len(cached) and blocks[same] == cached[same]:
            same += 1
        if event and not reuse:
            same = 1  # only layers 01 and 02
        size, read = sum(n for _, n in blocks), sum(n for _, n in blocks[:same])
        dollars += read * CACHE_READ + (size - read) * CACHE_WRITE + (CALLS - 1) * size * CACHE_READ
        dollars += CALLS * INJECTION * INPUT
        cached = blocks
    return dollars


def main():
    print(f"window {WINDOW}, output reserve {OUTPUT_RESERVE}, input budget {BUDGET}")
    print(f"triggers: soft {SOFT:.0%}, hard {HARD:.0%}, soft target {SOFT_TARGET:.0%}; {TURNS} turns")
    print()
    for policy in ("none", "summarise-only", "two-trigger"):
        rows = run(policy)
        over = [t for t, before, after, e in rows if after > 1.0]
        soft = [t for t, *_, e in rows if e == "soft"]
        hard = [t for t, *_, e in rows if e == "hard"]
        print(f"{policy:<15} first over budget: {over[0] if over else '-':>3}   "
              f"soft passes: {len(soft):>2}   summaries: {len(hard)} at turns {hard}")
    print()
    rows = run("two-trigger")
    reached = [t for t, _, after, e in rows if e == "soft" and after < SOFT_TARGET]
    missed = [(t, b, a) for t, b, a, e in rows if e == "soft" and a >= SOFT_TARGET]
    print("two-trigger policy, usage of the input budget before -> after")
    print(f"  soft passes that reached {SOFT_TARGET:.0%}: turns {reached}")
    t, b, a = missed[0]
    print(f"  first soft pass that did not: turn {t} ({b:.1%} -> {a:.1%})")
    for t, b, a, e in rows:
        if e == "hard":
            print(f"  summary: turn {t} ({b:.1%} -> {a:.1%})")
    print()
    print(f"input of the whole session, {CALLS} calls a turn, warm cache, in dollars")
    for policy in ("none", "summarise-only"):
        print(f"  {policy:<16} {session_cost(policy):.2f}")
    print(f"  {'two-trigger':<16} {session_cost('two-trigger'):.2f} if the cache before each change is read, "
          f"{session_cost('two-trigger', reuse=False):.2f} if not")


if __name__ == "__main__":
    main()
