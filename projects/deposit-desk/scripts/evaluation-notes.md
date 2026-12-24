## What was promised

These four sentences were written down before the first complete run:

1. In 300 random stretches of days, no payment breaks the policy.
2. Two servers that get the same call at the same moment pay once, in 100 of 100 rounds, and both name the same payment.
3. After a kill in the middle, no answered payment is missing and none is made twice, in 50 of 50 rounds.
4. With one rule removed and the tables' constraints off, the bookkeeper finds wrong payments every time. Otherwise the zero of the first promise would mean little.

## What the runs showed

The first three promises were kept. The fourth was missed for one rule. Without `wrong_amount`, no wrong money leaves, because the desk pays the sum from its records in any case. What goes wrong is that it pays another sum than the call named, and the bookkeeper, who sees only payments, cannot know that. The column "other sum" was added for this.

Two rows need a warning. Without `nothing_left`, the wrong payments are payments of zero. And without `day_is_full`, very few stretches of days go wrong, because random days seldom come near the day limit. For that rule, this test proves little, and the tests in `tests/` at the edge of the limit prove more.

## What this does not show

- No model took part. The calls are random, with amounts that we thought a model might send.
- One author wrote the desk, the random days and the bookkeeper. What this author never thought of is missing in all three.
- A killed program is not a power cut. We did not test what a disk does then.
