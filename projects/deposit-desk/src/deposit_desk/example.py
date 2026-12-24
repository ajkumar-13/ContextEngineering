"""An invented week at the tool library, always relative to today, so that the 30 days fit whenever you try it."""

from __future__ import annotations

from datetime import timedelta

from .desk import Desk

# member, tool, deposit, days since it was lent, days since it came back (None: still out), kept back
LOANS = [
    ("mira", "cordless drill", 40_00, 6, None, 0),
    ("mira", "extension ladder", 60_00, 12, 2, 0),
    ("oskar", "cider press", 400_00, 9, 1, 0),
    ("oskar", "hedge trimmer", 45_00, 20, 3, 12_50),
    ("juna", "tile cutter", 35_00, 80, 45, 0),
    ("juna", "wheelbarrow", 20_00, 30, 4, 20_00),
    ("pavel", "floor sander", 100_00, 5, 1, 0),
    ("pavel", "wallpaper steamer", 100_00, 5, 1, 0),
    ("pavel", "scaffold tower", 100_00, 5, 1, 0),
]


def fill(desk: Desk) -> None:
    today = desk.now().date()
    for member, tool, deposit, lent, back, kept in LOANS:
        loan_id = desk.lend(member, tool, deposit, on=today - timedelta(days=lent))
        if back is not None:
            desk.take_back(loan_id, kept, on=today - timedelta(days=back))
