"""What happens to an empty cell when a table becomes a line of words?

The script flattens a small price table, as a careless reader of a PDF would. Then it tries to put the
prices back into their columns by counting positions, and does the same job from a Markdown table.

In the output, look at Product C. Its price stands under Pro in the table, and under Basic after the
round trip through the flat line. The Markdown version keeps the empty cell. The prices are invented.
"""

HEADER = ["Product", "Basic", "Pro"]
ROWS = [["Product A", "$10", "$20"],
        ["Product B", "$15", "$30"],
        ["Product C", "", "$25"]]          # no Basic tier: this cell is empty


def flatten(header, rows):
    """What a reader of glyphs produces: every non-empty cell, left to right, top to bottom."""
    cells = header + [c for r in rows for c in r]
    return " ".join(c for c in cells if c)


def rebind(flat, header, labels):
    """Read the flat stream back into a grid by position, the only cue that is left.

    It assumes that every row is full, because nothing in the stream says otherwise.
    """
    toks = flat.split()
    out, i = {}, len(" ".join(header).split())
    for label in labels:
        i += len(label.split())
        out[label] = dict(zip(header[1:], toks[i:i + len(header) - 1]))
        i += len(header) - 1
    return out


def to_markdown(header, rows):
    """Write the table with its grid. An empty cell stays a cell, with a space in it."""
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines += ["| " + " | ".join(c if c else " " for c in r) + " |" for r in rows]
    return "\n".join(lines)


def lookup(markdown, product, tier):
    """Find a price by the names of its row and column, without counting positions."""
    rows = [[c.strip() for c in ln.strip("|").split("|")] for ln in markdown.splitlines()]
    col = rows[0].index(tier)
    return next(r[col] for r in rows[2:] if r[0] == product) or "(empty)"


if __name__ == "__main__":
    flat = flatten(HEADER, ROWS)
    print("flattened:", flat)
    back = rebind(flat, HEADER, [r[0] for r in ROWS])
    for r in ROWS:
        print(f"  read back by position, {r[0]}: {back[r[0]]}")
    md = to_markdown(HEADER, ROWS)
    print("as Markdown:")
    print(md)
    for product, tier in (("Product B", "Pro"), ("Product C", "Basic")):
        print(f"  {product}, {tier}: flat stream says {back[product].get(tier, '(missing)')}, "
              f"Markdown says {lookup(md, product, tier)}")
