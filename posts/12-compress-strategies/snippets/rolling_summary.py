"""What does a model get to read when it folds new turns into a running summary?

The script prints the prompt of a first fold for four invented lines of a conversation. No model is
called. `anthropic_complete` shows how the same prompt would go to Claude Sonnet 5.6 through Anthropic's
software development kit (SDK).

In the output, look at the order of the things to preserve. A remark that is not a decision, an open
question, a fact stated by the user or the conclusion of a tool has no place on that list.
"""

MODEL = "claude-sonnet-5-6"
THINKING_ROOM = 4_000   # Sonnet 5.6 has adaptive thinking always on, and it counts towards max_tokens; our choice


def fold_prompt(summary: str, new_turns: list[str], target_tokens: int = 300) -> str:
    """The prompt that folds new turns into a running summary, preserving decisions and facts."""
    prior = f"Existing summary:\n{summary}\n\n" if summary else ""
    convo = "\n".join(new_turns)
    return (
        f"{prior}New turns to fold in:\n{convo}\n\n"
        "Rewrite the summary for the agent that will continue this conversation. "
        "Preserve, in order: decisions and their reasoning; open questions; "
        "user-stated facts and preferences; tool conclusions (not verbatim output). "
        f"No politeness or filler. Bullet points, <= {target_tokens} tokens."
    )


def fold(summary, new_turns, complete, target_tokens=300):
    """complete(prompt, max_tokens) -> text is any model call; the summary it returns replaces the old one."""
    return complete(fold_prompt(summary, new_turns, target_tokens), target_tokens + 100)


def anthropic_complete(prompt, max_tokens):
    from anthropic import Anthropic  # imported here, because the printed example needs no SDK

    msg = Anthropic().messages.create(
        model=MODEL, max_tokens=max_tokens + THINKING_ROOM,
        messages=[{"role": "user", "content": prompt}],
    )
    if msg.stop_reason == "max_tokens":  # half a summary must not replace the history
        raise RuntimeError("the summary was cut off")
    # a thinking block can come before the text, so we take the text blocks and not simply the first block
    return "".join(block.text for block in msg.content if block.type == "text")


def main():
    batch = [
        "user: I am Priya; the project lead is Alice Moreno and we run Postgres 16.",
        "user: Find out why the nightly export job fails.",
        "tool search_logs: (120 rows) ERROR export: disk quota exceeded on /var/exports",
        "user: Decision: move the exports to the bucket acme-exports instead of a bigger disk.",
    ]
    print(fold_prompt("", batch))


if __name__ == "__main__":
    main()
