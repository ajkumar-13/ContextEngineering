"""Loads the offline parts of the email agent without the libraries that the whole agent needs.

The two scripts that show the drafter's request and the send gate import this file; it does nothing by
itself. The package `emailbot` needs python-dotenv, and its modules llm, replies and draft need the
anthropic, chromadb and voyageai libraries as soon as they are imported. The parts used here need only the
standard library: send_gate.py and memory.py are loaded whole, and three functions, _render_thread from
draft.py and pack_prior_replies and _embed from replies.py, are compiled from their exact source text.
So the scripts run the agent's own code, not a copy of it.
"""
import ast
import importlib.util
import sys
from pathlib import Path

COMPANION = Path(__file__).resolve().parent / "project" / "email-reply-agent"
SRC = COMPANION / "src" / "emailbot"


def load_module(name: str):
    """Load one stdlib-only module of the agent from its file, bypassing the package __init__."""
    spec = importlib.util.spec_from_file_location(f"emailbot_{name}", SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod   # dataclasses look the module up while the class is built
    spec.loader.exec_module(mod)
    return mod


def load_function(file: str, name: str, env: dict | None = None):
    """Compile one top-level function of one of the agent's files from its source text, with the globals in env."""
    path = SRC / file
    text = path.read_text(encoding="utf-8")
    node = next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == name)
    ns: dict = dict(env or {})
    exec(compile("from __future__ import annotations\n" + ast.get_source_segment(text, node), str(path), "exec"), ns)
    return ns[name]


def source(file: str) -> str:
    return (SRC / file).read_text(encoding="utf-8")


if __name__ == "__main__":
    print("a helper for the other scripts; it prints nothing else")
