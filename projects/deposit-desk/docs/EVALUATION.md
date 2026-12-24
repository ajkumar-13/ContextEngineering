# Evaluation

Written by `scripts/evaluate.py` on 2026-12-24, with deposit-desk 0.1.0, mcp 2.4.1, Python 3.12.12 and Windows 10.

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

## 1. Bad days

300 random stretches of 60 steps, 13,056 calls of `repay_deposit`.

| | this desk | the first try |
|---|---:|---:|
| payments | 655 | 5,455 |
| stretches with a wrong payment | 0 | 300 |
| money that should have stayed | $0.00 | $301,566.25 |
| paid another sum than the call named | 0 | |
| wrong: after 30 days without the treasurer | 0 | 13 |
| wrong: another part | 0 | 63 |
| wrong: more than is owed | 0 | 2444 |
| wrong: only a part | 0 | 221 |
| wrong: tool still out | 0 | 2331 |

What this desk answered:

| answer | calls |
|---|---:|
| refused | 8,096 |
| not a valid call, or an error | 1,871 |
| already_paid | 1,814 |
| waiting_for_treasurer | 742 |
| paid | 533 |

### With one protection removed

The first 50 stretches again, each time without one rule. "Tables" means the constraints of the database, which refuse a second payment, a large one without a request, and an empty one. "Other sum" counts payments of a sum that the call had not named.

| removed | bad stretches | wrong money | bad stretches, tables off too | wrong money | other sum |
|---|---:|---:|---:|---:|---:|
| `not_returned` | 49 | $15,604.81 | 49 | $15,604.81 | 0 |
| `nothing_left` | 0 | $0.00 | 30 | $0.00 | 0 |
| `wrong_amount` | 0 | $0.00 | 0 | $0.00 | 36 |
| `too_late` | 11 | $769.97 | 11 | $769.97 | 0 |
| `over_limit` | 0 | $0.00 | 33 | $9,095.11 | 0 |
| `day_is_full` | 1 | $120.00 | 1 | $120.00 | 0 |
| `asked_before` | 0 | $0.00 | 39 | $7,204.82 | 0 |

## 2. Two servers at once

| | |
|---|---:|
| rounds | 100 |
| one paid, one told so | 100 |
| other | 0 |
| payments | 100 |
| audit problems | 0 |

## 3. Killed while it pays

| | |
|---|---:|
| rounds | 50 |
| killed before the end | 31 |
| answers that the file did not hold | 0 |
| wrong files after the kill | 0 |
| wrong files at the end | 0 |

## 4. Speed

| | |
|---|---:|
| calls | 100 |
| start in s | 1.6 |
| find_loans in ms | 4.2 |
| repay_deposit in ms | 8.7 |
