# Architecture

![The host starts the server, which passes calls to the desk. The command line for people uses the same desk. The desk asks the rules and writes one SQLite file.](diagrams/architecture.svg)

| Module | Its job |
|---|---|
| `rules.py` | the policy: six rules, each with its sentence and its check. No file, no clock, no network |
| `desk.py` | the records in one SQLite file. Looks, asks the rules, writes the result and the line in the log, in one transaction |
| `server.py` | the MCP side: three tools, a resource, a prompt. Holds no rule |
| `cli.py` | the side for people: lending, taking back, releasing, reading the log |
| `example.py` | nine invented loans, dated from today |

## A repayment, step by step

1. The host sends `repay_deposit` with a loan id and an amount. The MCP package checks the types. What is no number ends here and is not in the log.
2. The desk takes its turn at the file (`BEGIN IMMEDIATE`). Another program that wants to write waits, for up to ten seconds.
3. If the loan is paid, the first payment is the answer.
4. The desk collects the facts from its own records: deposit, amount kept back, day of the return, sum paid today. The rules decide.
5. A refusal is written into the log. If the treasurer has to decide, one request is stored, and a repeated call finds it again. Otherwise the payment is written, with the amount from the records.
6. The commit. Only after it does the answer go out.

The treasurer's yes takes the same way. The rules that allow no payment are asked again, because the records may have changed. The payment then belongs to the request.

## Numbers that were chosen

| Number | Value | Why |
|---|---|---|
| `LIMIT` | $100 | the amount that the library loses without grief if everything else fails |
| `DAY_LIMIT` | $300 | bounds the damage of many small payments |
| `CLAIM_DAYS` | 30 | the thirtieth day still counts |
| `NOTES_A_DAY` | 20 | a loop must not bury the notes that matter |
| `WAIT` | 10 s | longer than any transaction here takes |

Days are the days of the computer's own calendar. Each transaction reads the clock once, so a payment at midnight belongs to one day.

## A request and a corrected return

If somebody corrects the day or what is kept back, or takes the return back, a waiting request and a refused one become void, because both were about the return as it stood. The log has a line for it. No new request is made until the assistant calls again, and that call is judged anew. A treasurer who has refused 110 dollars has not refused the 90 that are left after a repair.
