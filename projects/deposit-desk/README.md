# deposit-desk

`ctx-p01` of the Context Engineering series. A local MCP server that pays back the deposits of an invented tool library. The assistant asks for a payment, six rules decide it against the desk's own records, and people record the returns and release large sums through commands that the assistant does not have. It goes on from [post 29](ctx-029), whose server checks the limit and leaves the other rules to the reader, and uses ideas from posts [15](ctx-015), [22](ctx-022) and [23](ctx-023).

The page for readers is `index.md`. This file and `docs/` are for people who work on the code. `project.yaml` holds the state of the release.

## Where things are

| Path | What it holds |
|---|---|
| `index.md`, `frontmatter.yaml`, `diagrams/` | the page on the website |
| `download/` | the readers' manual, the list of files they get, and the archive |
| `src/deposit_desk/` | the server, the desk, the rules and the commands |
| `scripts/visit.py` | an afternoon at the counter over stdio |
| `scripts/evaluate.py`, `scripts/bookkeeper.py` | the evaluation, which writes `docs/EVALUATION.md` and `docs/EVALUATION.json` |
| `docs/ARCHITECTURE.md`, `docs/adr/` | the parts, a call step by step, and five decisions |
| `docs/SECURITY.md` | whom the desk holds against, and what is left open |

## Quickstart

From this directory, with [uv](https://docs.astral.sh/uv/):

```bash
uv sync --frozen
uv run python scripts/visit.py
uv run deposit-desk init
uv run deposit-desk show
```

`download/README.md` shows the rest: the configuration for a host, the answers, the commands for people, and what to change.

## Checks

```bash
uv run pytest --cov=src
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run python scripts/evaluate.py
```

After a change to a file that readers get, build the archive again with `readerzip.py` of the shared standard. After a new evaluation, run `diagrams/src/03-one-rule-less.py` again and compare the numbers on the page.

## What was measured

On 2026-12-24, on Windows (`docs/EVALUATION.md`):

- 13,056 random calls in 300 stretches of days: 0 wrong payments. A server that knows only the deposit and the limit: wrong payments in all 300, $301,566.
- Two servers and the same call at once: one payment in 100 of 100 rounds.
- 50 rounds with a killed program, 31 of them caught before the end: nothing lost, nothing doubled.
- One check removed: wrong payments for every check but `wrong_amount`, which guards the agreement and not the money.
- Median time of a call over stdio: 4.2 ms for `find_loans`, 8.7 ms for `repay_deposit`.

## Limits

- A payment is an entry in a file. No payment service is connected.
- The assistant can read every loan, and there is no login.
- Whoever can write the file, or run commands as its owner, can do everything.
- No language model took part in the evaluation, and no host program other than the scripts and tests has started the server yet.
- Tested on Windows only. No person other than its author has attacked or used it yet.

## Contributing

The series takes no outside contributions, and corrections go through its website. The owner is Ajay.

Licence: MIT for the code, CC BY 4.0 for the text and the figures (see `LICENSE`).
