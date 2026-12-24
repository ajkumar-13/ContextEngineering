# Security notes

## Whom it holds against

**The assistant,** with everything that it has read. We assume that a model may send any call in any order, with any argument, because a text that it reads can steer it. We also assume that the host asks nobody.

- It can cause a payment only for a loan that a person has recorded as returned, of exactly the open amount, once, up to $100, and up to $300 a day for all loans together. What the treasurer releases comes on top.
- It cannot record a return, approve a request or change a loan. There is no tool for that, and an argument such as `approved_by` is ignored.
- The treasurer sees facts from the records and nothing that a model wrote. Notes of the assistant are marked as such, and control characters in them are made visible.
- The message of a member reaches the prompt as one JSON string. That makes a trick harder and does not prevent it. The rules hold either way.

**Accidents:** repeated calls, two hosts at once, a program that is killed, a file that is locked, moved or full.

## What it does not hold against

- **Whoever can write the file, or run commands as the same user.** An assistant with a terminal on the same account can answer as the treasurer, or edit the database. The question for a terminal in `treasurer` is a reminder and no lock. Put the file under another account.
- **A person who enters something false,** or says yes without reading.
- **Curiosity.** The assistant can read every loan, because the volunteer at the counter may. There is no login. Do not put this server in front of members.
- **A flood.** There is no limit on calls. Each refused call adds a line of about a hundred bytes to the log.
- **A forged log.** The tables refuse to change or delete a payment or a line in the log, and `log` compares the two. Whoever can write the file can remove that protection, and can change both.
- **An old copy of the file.** After a restore, the desk does not know the payments that were made since the copy, and would make them again. `log` cannot notice this, because the copy is consistent in itself.
- **A wrong clock.** The 30 days and the day limit follow the computer's calendar.

## Data

The file holds the names of members, tools and sums, unencrypted. It contains no key and no password. The program reads no environment variable and opens no connection. It writes nothing outside the file, apart from error messages on the standard error stream, which most hosts keep in a log. Those can contain the path of the file.

## Dependencies

At run time: `mcp` and `pydantic`, with what they need, pinned with hashes in `uv.lock`. `mcp` brings a web server and a client with it, which are not started here.

`pip-audit` found no known vulnerability in the 30 pinned packages on 2026-12-24.
