"""How does a scratchpad carry the state of a task from one iteration to the next?

The script prints a fresh task.md with four open items, runs two iterations of read, act and write,
and prints the file again. Compare the two versions: two boxes are ticked, and two notes have
appeared that a later iteration will need. The last line shows that the file alone is enough to
find the next step.

No model is called. What the agent's tool calls would have found is fixed in ITERATIONS.
"""

FRESH = """# Task: add rate limiting to the /login endpoint

## Plan
- [ ] Find where /login is defined
- [ ] Add a token-bucket limiter (5 attempts / 15 min / IP)
- [ ] Return 429 with a Retry-After header
- [ ] Add a test for the limit and the reset

## Notes
(empty)
"""

# What the tool calls of two iterations found: (result for the plan item, note for later iterations).
ITERATIONS = [
    ("routes/auth.py:42",
     "Existing middleware stack is in app/middleware.py; add the limiter there, not in the route, "
     "so it also covers /login/mfa."),
    (None,
     "Redis is already a dependency: use it for the bucket, not in-process state."),
]


def first_open_item(text: str) -> str | None:
    """Read: recover the state and return the first unchecked plan item."""
    for line in text.splitlines():
        if line.startswith("- [ ] "):
            return line
    return None


def write_back(text: str, item: str, result: str | None, note: str) -> str:
    """Write: tick the item (with its result) and append the note the next iteration needs."""
    done = item.replace("- [ ] ", "- [x] ", 1) + (f" ({result})" if result else "")
    text = text.replace(item, done, 1)
    return text.replace("(empty)\n", "") + f"- {note}\n"


def main() -> None:
    text = FRESH
    print(text)
    for result, note in ITERATIONS:
        item = first_open_item(text)          # read
        # act: the agent's tool calls happen here; their outcome is (result, note)
        text = write_back(text, item, result, note)   # write
    print("--- after two iterations ---\n")
    print(text)
    print("next item:", first_open_item(text))


if __name__ == "__main__":
    main()
