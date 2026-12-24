# 0001. The amount in a call is a check, not an order

- Status: accepted
- Date: 2026-12-24

## Context

A repayment tool usually takes an amount and tests whether it is allowed: positive, finite, not above the deposit, not above a limit, together with earlier payments not above either. Each test can be forgotten, and small parts get past a limit.

| Way | Why not |
|---|---|
| The amount is an order, with limits | every test above is needed, and a running total |
| No amount at all | the right sum is paid, but the host's question "allow this call?" shows no sum, so neither the volunteer nor the member can object |
| The amount has to equal what the records say | chosen |

## Decision

`repay_deposit` pays the open amount from the records or nothing. The amount in the call has to be equal to it. There are no partial payments, and a loan has at most one payment.

## Consequences

- Negative, split, doubled and invented amounts all fail one comparison.
- The comparison protects the agreement and not the till: with the rule removed, the desk still pays the open amount (`docs/EVALUATION.md`, part 1).
- A library that wants to pay in instalments needs another design.
