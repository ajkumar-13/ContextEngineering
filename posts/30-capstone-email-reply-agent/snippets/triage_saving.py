"""What the triager saves in a week, from the list prices of two models and stated sizes.

The prices are the ones on Anthropic's pricing page on 24 December 2026, in dollars for a million tokens. The
inbox and the sizes of the calls are assumptions, written down here so that you can judge them. The output
tokens of a call include the model's thinking.
"""
from fractions import Fraction

HAIKU = (Fraction("0.10"), Fraction("0.50"))    # Claude Haiku 5.5: input, output
SONNET = (Fraction(2), Fraction(10))            # Claude Sonnet 5.6: input, output
TRIAGE_CALL = (500, 150)                        # assumed tokens: input, output
DRAFT_CALL = (1000, 500)                        # assumed tokens: input, output
THREADS, NEED_REPLY = 90, 30                    # an assumed week


def cost(price: tuple, tokens: tuple) -> Fraction:
    """Dollars for one call."""
    return sum(p * n for p, n in zip(price, tokens)) / 1_000_000


if __name__ == "__main__":
    triage, draft = cost(HAIKU, TRIAGE_CALL), cost(SONNET, DRAFT_CALL)
    everything, sorted_first = THREADS * draft, THREADS * triage + NEED_REPLY * draft
    print(f"one triage call  ${float(triage):.6f}")
    print(f"one draft call   ${float(draft):.6f}")
    print(f"draft everything:  {THREADS} drafts                    ${float(everything):.2f} a week")
    print(f"triage first:      {THREADS} triage calls, {NEED_REPLY} drafts   ${float(sorted_first):.2f} a week")
    print(f"saved: {float(100 * (everything - sorted_first)):.0f} cents a week, {float(1 - sorted_first / everything):.0%} of the bill")
    print(f"drafts that are never asked for: {THREADS - NEED_REPLY}")
    print(f"the triager pays once it filters out more than {float(triage / draft):.1%} of the threads")
