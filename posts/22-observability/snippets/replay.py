"""Can a replay of old questions stop a release that breaks some answers?

Eight questions from the trace store are run again, first with the old system prompt (v12) and then with a
tidied one (v13) that has lost a line. Two checks look at each result: the route is compared exactly, and the
answer goes through a small rubric. In the output, look at which check notices the lost line.

No model is called. `stand_in_model` takes its place, so every run prints the same result. It states the
refund window only when the system prompt tells it to. A real model can depend on a line in the same way. In a
live replay, the same loop would call the model, with the whole recorded input, and a rubric or judge as in
post 20 would grade the answer.
"""

PROMPT_V12 = (
    "You are the support agent for Acme.\n"
    "Always state the refund window: 30 days from delivery.\n"
    "Answer in at most three sentences."
)
# The "cleanup" release: somebody thought that the refund line was redundant and removed it.
PROMPT_V13 = "You are the support agent for Acme.\nAnswer in at most three sentences."

# The fixtures: an id, the question, and the route that was recorded when the question first came in.
FIXTURES = [
    ("fx-01", "Where is my order 4417?", "orders"),
    ("fx-02", "Can I return the blue kettle?", "refunds"),
    ("fx-03", "Change my delivery address, please.", "orders"),
    ("fx-04", "Why was I charged twice?", "billing"),
    ("fx-05", "How do I get a refund for a broken lamp?", "refunds"),
    ("fx-06", "Do you ship to Canada?", "orders"),
    ("fx-07", "I want my money back for the chair.", "refunds"),
    ("fx-08", "Update the card on my account.", "billing"),
]


def route(question):
    """Sort a question by its words. No model and no prompt take part, so the check can be exact."""
    q = question.lower()
    if any(w in q for w in ("refund", "return", "money back")):
        return "refunds"
    if any(w in q for w in ("charged", "card", "invoice")):
        return "billing"
    return "orders"


def stand_in_model(system, question):
    """Take the place of the model: same input, same answer."""
    if route(question) == "refunds":
        answer = "Yes, start the return from the Orders page."
        if "refund window" in system:
            answer += " Refunds are accepted within 30 days from delivery."
        return answer
    return "Here is how to do that from your account page."


def rubric(question, answer):
    """Check the answer by what it says and not by its wording: a refund answer must state the window."""
    return route(question) != "refunds" or "30 days" in answer


def replay(system):
    """Run all fixtures with one system prompt; return the ids whose route or answer fails."""
    route_diffs, failures = [], []
    for fid, question, recorded_route in FIXTURES:
        if route(question) != recorded_route:
            route_diffs.append(fid)
        if not rubric(question, stand_in_model(system, question)):
            failures.append(fid)
    return route_diffs, failures


def main():
    print(f"fixtures frozen from the trace store: {len(FIXTURES)}")
    for name, system in (("v12 (baseline)", PROMPT_V12), ("v13 (cleanup)", PROMPT_V13)):
        route_diffs, failures = replay(system)
        n = len(FIXTURES)
        print(f"prompt {name}: routes match {n - len(route_diffs)}/{n}, "
              f"rubric passes {n - len(failures)}/{n}"
              + (f"; failing {', '.join(failures)}" if failures else ""))
    print("gate: " + ("block v13" if replay(PROMPT_V13)[1] else "pass v13"))


if __name__ == "__main__":
    main()
