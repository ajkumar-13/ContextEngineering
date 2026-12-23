"""What happens to a page with two columns when its words are read by position?

The script sets six short lines on a toy page: three on refunds on the left, three on shipping on the
right. A PDF stores characters with positions, so each word here is a triple of x, y and text.

The output shows the page twice. Sorted by position, the two texts are mixed line by line, although no
word is missing. Read column by column, both are whole. The second way works only because we tell the
script where the gap between the columns is. A layout-aware parser has to find that gap itself.
"""

LEFT = ["Refunds over 500 dollars", "need a manager's approval", "within two working days."]
RIGHT = ["Shipping is free on orders", "above 50 dollars to the", "mainland only."]
COLUMN_X = {"left": 72, "right": 320}      # x of each column's left edge, in points
LINE_H = 14                                # line height, in points


def layout(left, right):
    """Place every word of both columns on the page: (x, y, word)."""
    words = []
    for x0, lines in ((COLUMN_X["left"], left), (COLUMN_X["right"], right)):
        for row, line in enumerate(lines):
            x = x0
            for w in line.split():
                words.append((x, 100 + row * LINE_H, w))
                x += 6 * len(w) + 4                # a rough width: 6 points per letter, 4 per space
    return words


def by_position(words):
    """Sort the words top to bottom, then left to right, and ignore the columns."""
    return " ".join(w for _, _, w in sorted(words, key=lambda t: (t[1], t[0])))


def by_column(words, gutter_x):
    """Split the page at the gutter, the gap between the columns. Then read each column to its end."""
    cols = ([t for t in words if t[0] < gutter_x], [t for t in words if t[0] >= gutter_x])
    return " ".join(by_position(c) for c in cols)


if __name__ == "__main__":
    page = layout(LEFT, RIGHT)
    print("by position:", by_position(page))
    print("by column:  ", by_column(page, gutter_x=COLUMN_X["right"] - 8))
