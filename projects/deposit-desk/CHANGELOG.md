# Changelog

All notable changes to this project are recorded here, in the form of [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow semantic versioning.

## [0.1.0] - 2026-12-24

The first version.

### Added

- The MCP server with `find_loans`, `repay_deposit`, `leave_note`, the resource `policy://deposits` and the prompt `answer_member`.
- Six rules, each with its sentence and its check (ADR 0004). The amount in a call is compared with the records and never paid as such (ADR 0001).
- Returns and approvals through commands for people (ADR 0002), and `not-returned` for a return on the wrong loan.
- One SQLite file with loans, requests, payments, notes and the log (ADR 0003).
- `scripts/visit.py`, one afternoon at the counter over stdio, and `scripts/evaluate.py` with a bookkeeper that does not know the rules module.

### Fixed before the release

- `log` did not notice when the last lines of the log had been cut off. It now also compares the count with the last number that the database gave out.
- A request that waited because of the day limit was answered without a reason on the next day. The reason is now stored with the request.
- A large sum was reported as over the limit and as over the day limit at once. Only the first is said now.
- `returned` could not correct the day of a return.
- `treasurer` ended in a Python error if somebody stopped it with Ctrl+C or ended the input. It now says that nothing was decided.
- `returned LOAN --on DAY` cleared the amount kept back, because a missing `--keep` counted as zero. Now it changes only what is named.
- A corrected day left a waiting request or a refusal as it was. It voids them now, and the log says so.
- `show`, `log` and `treasurer` could end in a Python error when Windows wrote them into a file or a pipe.
- A locked file was called a file of another version.
- A payment at midnight could count for one day and be written for the next.
- `find_loans` cut its list at 20 without a word, found nothing if a blank loan id stood beside a member, and did not find `Émile` as `émile`.
- `init` could leave an unusable file if it was stopped. The file now gets its name when it is complete.
- Every error of the database file reaches the assistant as one sentence. Before, only some did.
