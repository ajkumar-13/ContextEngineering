# 0005. A program that a host starts, without a port

- Status: accepted
- Date: 2026-12-24

## Context

MCP servers can speak over standard input and output or over HTTP. Over HTTP, whoever reaches the port can call the tools, and members could use the desk themselves. That needs a login for each caller.

## Decision

Version 0.1.0 speaks stdio only. The kind of the project is `cli`: nothing runs when no host is open, so there is no container and no runbook. The manual is the README of the download.

## Consequences

- One counter, one computer. Several hosts on it can share the file.
- HTTP is for a later version, after an identity for each caller.
