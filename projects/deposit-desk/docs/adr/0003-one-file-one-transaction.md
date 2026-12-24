# 0003. One SQLite file, and the log inside it

- Status: accepted
- Date: 2026-12-24

## Context

The desk needs a memory that survives a restart, and a log. A JSON file has to be written anew for each change, and two programs overwrite each other. A log in a second file can miss a payment, or tell of one that never happened, if the program stops between the two.

## Decision

- Everything lies in one SQLite file. A payment and its line in the log are written in one transaction.
- `BEGIN IMMEDIATE` takes the turn before the first look at the records, so that no other program can pay in between.
- The tables repeat three rules: one payment for a loan, no large payment without a request, and no empty one. Triggers refuse to change payments and the log.
- The server opens the file with `mode=rw`. If the file has been moved away, it reports an error and does not start an empty desk.

## Consequences

- Whoever can write the file can change payments and log together. A chain of hashes with a copy elsewhere would show that. It is not in this version.
- The file is no place for many servers over a network drive.
