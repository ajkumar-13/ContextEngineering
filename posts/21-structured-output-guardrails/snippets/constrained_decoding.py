"""Constrained decoding at toy scale: a mask that lets only valid JSON through.

The "model" is a fixed ranking and not a language model: for each context, it lists the tokens that it
would like to write next, best first. Left alone, it writes a preamble, a code fence, a capitalised
label, a priority of 7 and an extra field. The grammar accepts one shape,
{"category": <one of four labels>, "priority": <1 to 5>}. At each step it masks every token that would
leave this shape, and the decoder takes the best token that remains.

Look at step 6, where the mask changes the content and not only the form, and at the last run, where
the reply is cut off after five tokens.
"""
import json

LABELS = ['"refund"', '"shipping"', '"account"', '"other"']
DIGITS = [str(d) for d in range(1, 10)]
VOCAB = (['Sure, here is the JSON:', '\n~~~json\n', '{', '"category": ', '"Refund"'] + LABELS
         + [', ', '"priority": '] + DIGITS + ['"note": ', '"urgent"', '}', '\n~~~', '<end>'])

# What the model would like to write: the last token, or the last two -> its next tokens, best first.
RANK = {
    (None,): ['Sure, here is the JSON:', '{'],
    ('Sure, here is the JSON:',): ['\n~~~json\n'],
    ('\n~~~json\n',): ['{'],
    ('{',): ['"category": '],
    ('"category": ',): ['"Refund"', '"refund"', '"shipping"'],
    ('"Refund"',): [', '],
    ('"refund"',): [', '],
    ('"Refund"', ', '): ['"priority": '],
    ('"refund"', ', '): ['"priority": '],
    ('"priority": ',): ['7', '5', '4'],
    ('7',): [', ', '}'],
    ('5',): [', ', '}'],
    ('7', ', '): ['"note": '],
    ('"note": ',): ['"urgent"'],
    ('"urgent"',): ['}'],
    ('}',): ['\n~~~', '<end>'],
    ('\n~~~',): ['<end>'],
}


def ranking(out):
    """Rank the whole vocabulary for the next step: the listed tokens first, then all others."""
    prev = tuple(out[-2:]) if len(out) >= 2 else None
    listed = RANK.get(prev) or RANK.get(tuple(out[-1:]) if out else (None,), [])
    return listed + [t for t in VOCAB if t not in listed]


# The grammar as a finite-state machine: each state has its allowed tokens and the state that follows.
GRAMMAR = [
    (['{'], 1), (['"category": '], 2), (LABELS, 3), ([', '], 4), (['"priority": '], 5),
    (DIGITS[:5], 6), (['}'], 7), (['<end>'], None),
]


def decode(constrained, max_tokens=20):
    out, trace, state = [], [], 0
    while len(out) < max_tokens:
        ranked = ranking(out)
        if constrained:
            allowed, nxt = GRAMMAR[state]
            token = next(t for t in ranked if t in allowed)   # the best token that the mask leaves
            trace.append((len(out) + 1, len(allowed), ranked[0], token))
            state = nxt
        else:
            token = ranked[0]
        if token == '<end>':
            break
        out.append(token)
    return "".join(out), trace


def try_parse(text):
    try:
        return "parses: " + json.dumps(json.loads(text))
    except json.JSONDecodeError as e:
        return f"json.loads fails: {e}"


free, _ = decode(constrained=False)
print("unconstrained, the model's first choice at every step:")
print("  " + free.replace("\n", "\\n"))
print("  " + try_parse(free))

masked, trace = decode(constrained=True)
print("\nconstrained, the grammar masks every token that would break the shape:")
print("step  allowed  model's first choice      emitted")


def show(token):
    """Print a newline as \\n and leave out spaces at the ends."""
    return token.replace("\n", "\\n").strip()


for step, n, first, token in trace:
    flag = "" if first == token else "  (first choice masked)"
    print(f"{step:>4}  {n:>7}  {show(first):<24}  {show(token)}{flag}")
print("  " + masked)
print("  " + try_parse(masked))
overrides = sum(1 for _, _, first, token in trace if first != token)
print(f"  the mask overrode the model at {overrides} of {len(trace)} steps")

cut, _ = decode(constrained=True, max_tokens=5)
print("\nconstrained, but max_tokens = 5:")
print("  " + cut.rstrip())
print("  " + try_parse(cut))
