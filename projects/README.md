# Projects

The Context Engineering series has one project. The builds of Part V, the RAG chatbot of [post 28](ctx-028), the MCP server of [post 29](ctx-029) and the email reply agent of [post 30](ctx-030), are taught inside their posts, and their code lies there, under `posts/NN-slug/snippets/`.

- **ctx-p01 [deposit-desk](deposit-desk/README.md)** (a program for the command line and an MCP server), built after post 29: a local server that pays back the deposits of an invented tool library, for developers who give an assistant an action that cannot be taken back. Six rules are checked in code, people record returns and release large sums through commands of their own, and each loan is paid once, even after a kill. Version 0.1.0 (2026-12-24), under the git tag `deposit-desk-v0.1.0` in this repository; nothing is published to PyPI. It is evaluated with 13,056 random calls, two servers at once and killed programs (`deposit-desk/docs/EVALUATION.md`), and its dependencies were audited on that date (`deposit-desk/docs/SECURITY.md`). It shares no code with post 29.

A project gets its own directory here, with its own README, lockfile, tests, evaluation, and release notes.
