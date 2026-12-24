# Setting up and running the series

Every command the series needs, kept in one place for setting up a server or a fresh machine. Readers run a post's scripts from its code panel; the posts carry no commands. **For the axonn.in team:** the last section, "The website's code panel (for the axonn.in team)", lists everything the server needs for the code panel. Commands run from the series root unless a block changes directory.

## Environment

Python 3.11 or later and [uv](https://docs.astral.sh/uv/). The root `pyproject.toml` and `uv.lock` pin the packages the post scripts use: `tiktoken` and `pyyaml`.

```bash
uv sync
```

`tiktoken` downloads an encoding's vocabulary file the first time it is used and caches it. A server without network access needs that cache filled once, for `o200k_base` and `cl100k_base`:

```bash
uv run python -c "import tiktoken; [tiktoken.get_encoding(n) for n in ('o200k_base', 'cl100k_base')]"
```

## Post scripts

Every script at the top level of a post's `snippets/` runs with no arguments, needs no key and makes no model call, finishes in seconds, writes nothing into the repository, and prints what its post quotes:

```bash
uv run python posts/NN-slug/snippets/<name>.py
```

Posts 11, 15, 20, 28 and 30 import or read their own companion project, with no install. Post 20's `eval_gate.py` also loads post 11's `toy_rag.py`, so a runner that isolates posts must mount post 11's `snippets/` beside it.

## Companion projects

A companion lives at `posts/NN-slug/snippets/project/<name>/`, with its own `pyproject.toml` and tests.

### Offline tests

No test needs a key. Set `PYTHONDONTWRITEBYTECODE=1` to keep the tree clean.

```bash
uv run --with pytest python -m pytest -q -p no:cacheprovider posts/11-rag-in-depth/snippets/project/rag-from-scratch/tests        # 22 tests
uv run --with pytest python -m pytest -q -p no:cacheprovider posts/15-tools-and-mcp/snippets/project/tool-schemas/tests           # 23 tests
uv run --with pytest --with "mcp==2.3.0" python -m pytest -q -p no:cacheprovider posts/15-tools-and-mcp/snippets/project/mcp-quickstart/tests         # 20 tests
uv run --with pytest python -m pytest -q -p no:cacheprovider posts/20-evaluation/snippets/project/eval-ragas/tests                # 15 tests
uv run --with pytest --with rank-bm25 --with python-dotenv --with anthropic --with cohere --with voyageai python -m pytest -q -p no:cacheprovider posts/28-build-rag-chatbot/snippets/project/rag-chatbot/tests   # 22 tests
uv run --with pytest --with "mcp==2.3.0" --with pydantic python -m pytest -q -p no:cacheprovider posts/29-build-mcp-server/snippets/project/mcp-server-full/tests   # 15 tests
uv run --with pytest --with python-dotenv --with anthropic python -m pytest -q -p no:cacheprovider -c posts/30-capstone-email-reply-agent/snippets/project/email-reply-agent/pyproject.toml posts/30-capstone-email-reply-agent/snippets/project/email-reply-agent/tests   # 37 tests
```

### Post 11 and post 20: the online extras

`ragkit.generate` and `evalkit.judge` call a model. In the companion's directory, copy `.env.example` to `.env`, set `ANTHROPIC_API_KEY`, and install the extra:

```bash
uv sync --extra online
```

The packages do not read `.env` themselves, so start your own script with `uv run --env-file .env python <script>.py`.

### Post 15: the quickstart server

```bash
cd posts/15-tools-and-mcp/snippets/project/mcp-quickstart
uv sync --extra server
uv run python server.py        # speaks MCP over stdio; normally an MCP host starts it
```

### Post 28: the RAG chatbot, live

Needs `ANTHROPIC_API_KEY` (headers and answers), `VOYAGE_API_KEY` (embeddings), `COHERE_API_KEY` (re-ranking; optional, and commented out in `.env.example`) and, for the evaluation, `OPENAI_API_KEY` in `.env`.

```bash
cd posts/28-build-rag-chatbot/snippets/project/rag-chatbot
uv sync
cp .env.example .env                          # then fill in the keys
uv run python -m rag.ingest data/corpus
uv run python -m rag.chat
uv run python -m rag.eval
```

### Post 29: the MCP server, live

```bash
cd posts/29-build-mcp-server/snippets/project/mcp-server-full
uv sync
uv run python server.py        # speaks MCP over stdio; post 29, section 7, has the host configuration
```

### Post 30: the email reply agent, live

Needs `ANTHROPIC_API_KEY`, and `VOYAGE_API_KEY` for meaningful retrieval. Drafts are written to `data/drafts/`; no email is sent.

```bash
cd posts/30-capstone-email-reply-agent/snippets/project/email-reply-agent
uv sync
cp .env.example .env                          # then fill in the keys
uv run python -m emailbot.run
```

## Projects

**deposit-desk** (`projects/deposit-desk/`, id `ctx-p01`) is released as version 0.1.0. It has an environment of its own, with its own `uv.lock`. It needs no key and, once installed, no network.

```bash
cd projects/deposit-desk
uv sync --frozen
uv run pytest                            # the tests
uv run python scripts/visit.py           # a scripted afternoon over stdio
uv run python scripts/evaluate.py        # the whole evaluation; writes docs/EVALUATION.md
python ../../../series-standard/tools/readerzip.py .   # the zip for readers, from the sources
```

### The project page (for the axonn.in team)

The website shows `index.md` with the figures in `diagrams/`, the code files that `frontmatter.yaml` lists under `code_files`, for reading only, and the zip named under `download: file`. Nothing else in the folder is shown or downloadable. The import, the links by id and the check of the zip's SHA-256 are described in Section 9 of the AI Security series' `SETUP.md`, and the same rules hold here. In the list of the series, the project stands after post 29, whose Section 10 links to it.

## Figures

Every figure is regenerated from its source script, which needs the sibling `series-standard/` repository beside this one (two of post 29's also need the MCP SDK):

```bash
uv run python posts/NN-slug/diagrams/src/<name>.py
uv run --with "mcp==2.3.0" --with pydantic python posts/29-build-mcp-server/diagrams/src/02-permission-boundary.py
python ../series-standard/tools/figcheck.py posts/NN-slug/diagrams/<name>.svg
```

A source asserts that the phrases and numbers it draws are still in the post, so it fails when a reworded sentence leaves the figure behind.

## Checks

The author's checks, with the sibling `series-standard/` repository beside this one. The validator needs `jsonschema`, and stops with an error without it:

```bash
uv run --with jsonschema python ../series-standard/tools/validate.py . --strict            # the whole series
uv run --with jsonschema python ../series-standard/tools/validate.py . --posts 01 --strict # one post
uv run --with jsonschema python tools/lint_repo.py                                         # validator plus the series checks
python ../series-standard/tools/publish_rules.py .                # what is published
python ../series-standard/tools/build_questions_html.py .         # question review viewer into .review/
```

## The website's code panel (for the axonn.in team)

This section lists what the server needs so that the Run button works on all 50 scripts the posts show, which are the `.py` files at the top level of each `snippets/` folder. All 50 were run on 2026-12-22 on the author's Windows laptop with the locked environment, from a copy of the committed files, each from its own folder, with outgoing network connections refused and no API key set. All exited normally and printed a result. They were not run on Linux.

### Files

**The whole repository is the simplest choice.** Seven scripts read the companion project under their post's `snippets/project/`, which a copy of the top-level files would miss:

| Script | Reads |
|---|---|
| post 11, `toy_rag.py` | `snippets/project/rag-from-scratch/` |
| post 15, `catalogue_budget.py` and `refund_gate.py` | `snippets/project/tool-schemas/` and `snippets/project/mcp-quickstart/` |
| post 20, `eval_gate.py` | post 11's `snippets/`, its `project/` folder included |
| post 28, `offline_core.py` | `snippets/project/rag-chatbot/` |
| post 30, `drafter_request.py` and `send_gate_cases.py` | `snippets/project/email-reply-agent/` |

The companions need no installation: the scripts find them by their own position in the repository. No script writes into the repository, so it can be mounted read-only.

### Packages

Tested with Python 3.12.12. The versions are the ones `uv.lock` pins.

| Package | Version tested | Needed by |
|---|---|---|
| `tiktoken` | 0.14.0 | 9 scripts, listed below |

```bash
pip install tiktoken==0.14.0
```

This also installs `regex` and `requests`. The other 41 scripts need only the standard library.

### The tokeniser files

`tiktoken` downloads an encoding's vocabulary the first time a script uses it. **On a server without network access, put the two files in place first.** Otherwise these nine scripts stop with a `ConnectionError` traceback and exit status 1: post 03 `prefix_reuse.py` and `tokens.py`, post 04 `count_tokens.py`, post 12 `retention.py`, post 13 `orchestrator.py` and `sandbox.py`, post 15 `catalogue_budget.py`, post 28 `offline_core.py`, and post 30 `drafter_request.py`.

On a machine with network access, choose a folder and fill it:

```bash
export TIKTOKEN_CACHE_DIR=/opt/tiktoken-cache
mkdir -p "$TIKTOKEN_CACHE_DIR"
python -c "import tiktoken; [tiktoken.get_encoding(n) for n in ('o200k_base', 'cl100k_base')]"
```

It should then hold these two files, 5.3 MB together:

| File | Encoding | Size |
|---|---|---|
| `fb374d419588a4632f3f557e76b4b70aebbca790` | `o200k_base` | 3.6 MB |
| `9b5ad71b2ce5302211f9c61530b329a4922fc6a4` | `cl100k_base` | 1.7 MB |

Set `TIKTOKEN_CACHE_DIR` to that folder whenever a script runs. Without the variable, `tiktoken` looks in a `data-gym-cache` folder inside the system's temporary directory, which is lost when each run gets a fresh `/tmp`. With the variable set and the network blocked, all 50 scripts gave the same output as before.

### How to run a script

- From the script's own folder, `posts/<post>/snippets/`: `python <file>.py`, with no arguments and no input.
- Network: none, once the tokeniser files are in place. No script calls a model or needs an API key.
- Writable space: a small `/tmp`. Post 13's `sandbox.py`, post 26's `edit_hooks.py` and post 30's `drafter_request.py` create a temporary folder there and remove it.
- Allow child processes: `sandbox.py` and `edit_hooks.py` start a second Python.
- Set `PYTHONDONTWRITEBYTECODE=1` if the checkout is read-only.

### Limits

The panel's limits of 180 seconds and 1 GB of memory are far more than enough. No script took more than 2 seconds or 120 MB.

### Checking the installation

Run this from the series root, with `TIKTOKEN_CACHE_DIR` set. It should print nothing:

```bash
for f in posts/*/snippets/*.py; do
  out=$(cd "$(dirname "$f")" && python "$(basename "$f")" 2>&1) || echo "FAILED  $f"
  [ -n "$out" ] || echo "EMPTY   $f"
done
```

## The mystery cases (for the axonn.in team)

A mystery case is a page of its own at the end of a part, in `cases/<slug>/`, with an `index.md`, a `frontmatter.yaml` and one figure. There is one for each part, with eight or nine questions in the text. A case has no quiz and no script.

| Part | Folder | Id | Stands after |
|---|---|---|---|
| I | `cases/the-bull-in-the-long-meadow/` | `ctx-c01` | `ctx-006` |
| II | `cases/the-night-ferry/` | `ctx-c02` | `ctx-013` |
| III | `cases/the-globe-in-lot-62/` | `ctx-c03` | `ctx-019` |
| IV | `cases/good-luck-walter/` | `ctx-c04` | `ctx-025` |
| V | `cases/the-postcard-clue/` | `ctx-c05` | `ctx-030` |

How to import and show a case, and how it fits into the series map, is described in Section 10 of the AI Security series' `SETUP.md`. The same rules hold here: skip a case whose `status` is `draft`, and link it by its id.
