# deposit-desk

A small server for the Model Context Protocol (MCP). It helps the assistant at the counter of an invented tool library to pay back deposits: it looks loans up, pays small sums by itself, sends large or late ones to the treasurer, and writes everything down.

It runs on your computer, keeps its records in one file, opens no port and no connection, and needs no key. No money moves: a payment is an entry in the file. This folder belongs to a project page on axonn.in, which explains how it was built and tested.

## Install

You need [uv](https://docs.astral.sh/uv/). In this folder:

```bash
uv sync --frozen --no-dev
uv run --no-dev deposit-desk --help
```

It runs on Python 3.11, 3.12 or 3.13, which uv installs if you do not have it.

## See it work, without a host

```bash
uv run --no-dev python scripts/visit.py
```

The script starts the server as a host would, plays one afternoon at the counter, stops the server in the middle, and prints every call with its answer. It uses a temporary folder and changes nothing else.

## Connect it to a host

Make a file with nine invented loans:

```bash
uv run --no-dev deposit-desk init
```

It prints the path of the new file, `desk.sqlite3`. Put this into the configuration of your host, with your own two paths. On Windows, write them with `/`.

```json
{
  "mcpServers": {
    "deposit-desk": {
      "command": "uv",
      "args": ["run", "--no-dev", "--project", "/path/to/deposit-desk",
               "deposit-desk", "--db", "/path/to/deposit-desk/desk.sqlite3", "serve"]
    }
  }
}
```

Hosts that read this form are, for example, Claude Desktop (`claude_desktop_config.json`) and Claude Code (`.mcp.json` in a project). If the host does not find `uv`, give the full path to it.

| The host sees | What it is |
|---|---|
| `find_loans(member, loan_id)` | shows the 20 newest loans that fit, their state and the open amount, and counts the rest; changes nothing |
| `repay_deposit(loan_id, amount)` | pays the open amount, or says why not |
| `leave_note(text, queue)` | a note for a person, at most 20 a day |
| `policy://deposits` | the rules, as a document |
| `answer_member(message)` | a prompt for a reply to a member |

## What the answers mean

| `outcome` | Meaning |
|---|---|
| `paid` | paid now, with the number of the payment |
| `already_paid` | it was paid before; this is the first payment's number, and nothing more was paid |
| `waiting_for_treasurer` | nothing is paid yet; the treasurer decides |
| `refused` | nothing is paid; `because` has the reason |

## The commands for people

Put `--db PATH` before the command if the file is not `desk.sqlite3` in the folder where you are.

| Command | What it does |
|---|---|
| `init` | makes a file with invented loans; with `--empty`, without loans. If it is stopped halfway, it leaves a file named `unfinished-...`, which you can delete |
| `lend MEMBER TOOL DEPOSIT` | records that a tool goes out, for example `lend mira "tile cutter" 35` |
| `returned LOAN` | records that it is back; `--keep 12.50` keeps something back, `--on 2026-12-20` names the day |
| `not-returned LOAN` | takes back a return that was entered for the wrong loan |
| `show` | lists the loans, what waits for the treasurer, and the notes |
| `treasurer` | shows each waiting request and asks for yes or no; with `--again`, the refused ones too |
| `log` | prints the log and compares it with the payments |
| `policy` | prints the rules |
| `serve` | is for the host; you do not need to start it yourself |

Until a deposit is paid, you can enter `returned` again to correct it. Only what you name is changed: `--on` leaves the amount kept back as it is, and `--keep` leaves the day. `--keep 0` keeps nothing back any more. A correction voids a request that waits, and a refusal. A loan that was entered wrongly cannot be changed or deleted; leave it as out, and enter it again.

`treasurer` needs a real terminal window. In Git Bash on Windows, use PowerShell or the command prompt instead.

Exit codes: 0 if it worked, 1 if `log` found a difference, 2 if the command could not do its work.

## Who can do what

The assistant has no tool that records a return or approves a payment. **But a program that can run commands as you can also run these commands, or change the file.** So do not give the same assistant a terminal on the same account. For real money, let the file belong to another user of the computer.

## Change it

- **A rule** is one entry in `src/deposit_desk/rules.py`: a sentence, a check, and what follows if the check fails. The policy that the assistant reads is made from the same list. Add a test at the edge of your rule in `tests/test_rules.py`.
- **The limits** are three numbers at the top of that file. The table of payments repeats `LIMIT` when a file is made, so a file that exists keeps its old limit as a second check. Make a new file after raising it.
- **Another kind of desk**, for keys, costumes or books, needs other words in `server.py` and `example.py`. The rules, the file and the log can stay.
- **Real payments** need a payment service. Give it our payment number as its key against repetition, and send the order after the commit.

## Tests and evaluation

```bash
uv sync --frozen
uv run pytest
uv run python scripts/evaluate.py --quick
```

The full evaluation, without `--quick`, takes about a quarter of an hour and writes `docs/EVALUATION.md` again. `docs/ARCHITECTURE.md` explains the parts, and `docs/SECURITY.md` what they protect against and what not.

## Licence

MIT for the code, CC BY 4.0 for the text and the figure. See `LICENSE`.
