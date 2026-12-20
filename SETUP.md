# Setting up and running the series

Every command the series needs, kept in one place for setting up a server or a fresh machine. Readers run a post's scripts from its code panel; the posts carry no commands. Commands run from the series root unless a block changes directory.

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
uv run --with pytest python -m pytest -q -p no:cacheprovider posts/11-rag-in-depth/snippets/project/rag-from-scratch/tests        # 8 tests
uv run --with pytest python -m pytest -q -p no:cacheprovider posts/15-tools-and-mcp/snippets/project/tool-schemas/tests           # 8 tests
uv run --with pytest python -m pytest -q -p no:cacheprovider posts/15-tools-and-mcp/snippets/project/mcp-quickstart/tests         # 7 tests
uv run --with pytest python -m pytest -q -p no:cacheprovider posts/20-evaluation/snippets/project/eval-ragas/tests                # 6 tests
uv run --with pytest --with rank-bm25 --with python-dotenv --with openai --with cohere --with voyageai --with chromadb python -m pytest -q -p no:cacheprovider posts/28-build-rag-chatbot/snippets/project/rag-chatbot/tests   # 5 tests
uv run --with pytest --with "mcp==2.3.0" --with pydantic python -m pytest -q -p no:cacheprovider posts/29-build-mcp-server/snippets/project/mcp-server-full/tests   # 6 tests
uv run --with pytest --with pydantic --with python-dotenv --with openai python -m pytest -q -p no:cacheprovider -c posts/30-capstone-email-reply-agent/snippets/project/email-reply-agent/pyproject.toml posts/30-capstone-email-reply-agent/snippets/project/email-reply-agent/tests   # 7 tests
```

### Post 11 and post 20: the online extras

`ragkit.generate` and `evalkit.judge` call a model. In the companion's directory, copy `.env.example` to `.env`, set `ANTHROPIC_API_KEY`, and install the extra:

```bash
uv sync --extra online
```

### Post 15: the quickstart server

```bash
cd posts/15-tools-and-mcp/snippets/project/mcp-quickstart
uv sync --extra server
uv run python server.py        # speaks MCP over stdio; normally an MCP host starts it
```

### Post 28: the RAG chatbot, live

Needs `OPENAI_API_KEY` (headers, answers and the judge), `VOYAGE_API_KEY` (embeddings) and `COHERE_API_KEY` (re-ranking; without it the pipeline skips that stage) in `.env`.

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

Needs `OPENAI_API_KEY`, and `VOYAGE_API_KEY` for meaningful retrieval. Drafts are written to `data/drafts/`; no email is sent.

```bash
cd posts/30-capstone-email-reply-agent/snippets/project/email-reply-agent
uv sync
cp .env.example .env                          # then fill in the keys
uv run python -m emailbot.run
```

## Figures

Every figure is regenerated from its source script, which needs the sibling `series-standard/` repository beside this one (two of post 29's also need the MCP SDK):

```bash
uv run python posts/NN-slug/diagrams/src/<name>.py
uv run --with "mcp==2.3.0" --with pydantic python posts/29-build-mcp-server/diagrams/src/02-permission-boundary.py
python ../series-standard/tools/figcheck.py posts/NN-slug/diagrams/<name>.svg
```

A source asserts that the phrases and numbers it draws are still in the post, so it fails when a reworded sentence leaves the figure behind.

## Checks

The author's checks, with the sibling `series-standard/` repository beside this one:

```bash
python ../series-standard/tools/validate.py . --strict            # the whole series
python ../series-standard/tools/validate.py . --posts 01 --strict # one post
python tools/lint_repo.py                                         # validator plus the series checks
python ../series-standard/tools/publish_rules.py .                # what is published
python ../series-standard/tools/build_questions_html.py .         # question review viewer into .review/
```
