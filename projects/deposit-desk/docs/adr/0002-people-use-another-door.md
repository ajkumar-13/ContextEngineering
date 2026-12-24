# 0002. Facts and approvals come through another door

- Status: accepted
- Date: 2026-12-24

## Context

Two things decide about money: that the tool is back, and that the treasurer agrees. Both could be MCP tools. A form in the host (elicitation) could ask for the approval in the middle of a call.

## Decision

- `returned` and `treasurer` are commands for people. The server has no tool for either, and a test compares the whole list of tools and parameters.
- A yes belongs to one stored request, for one loan and one amount. It pays at once, so the assistant is not needed again and has nothing to pass on.
- `treasurer` needs a terminal, so that a pipe does not answer by accident.

## Consequences

- A form in the host would reach the volunteer at the counter, who is not the treasurer.
- A program that can run commands as the same user has both doors. `docs/SECURITY.md` says so, and the page as well.
