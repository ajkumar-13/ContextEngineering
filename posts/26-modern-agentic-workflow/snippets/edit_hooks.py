"""Two hooks for a coding agent's edits, and a demo that calls them as Claude Code would (post 26, Section 6).

`guard` answers before an Edit or Write tool call, `compile_check` after one. The host sends the event as JSON on
standard input, and the hook answers with its exit code: 0 raises no objection, and 2 sends the message on standard
error to the model (Anthropic, "Hooks reference", Claude Code documentation, consulted 24 December 2026).

What the output shows: the guard blocks an edit in vendor/ and one outside the project, and it still does so when the
agent has changed into vendor/ first. The last line is a syntax error that goes back to the model.
What to look for: the guard only ever sees the calls that the host sends it. A shell command is not among them.

The demo works in a temporary directory and uses the standard library only.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PROTECTED = ("vendor", "legacy")   # directories the agent may read but never edit


def guard(event):
    """PreToolUse on Edit|Write: block an edit outside the project or inside a protected directory."""
    root = Path(os.environ["CLAUDE_PROJECT_DIR"]).resolve()   # not event["cwd"], which follows every cd
    target = (root / event["tool_input"]["file_path"]).resolve()
    if not target.is_relative_to(root):
        return 2, "blocked: the file is outside the project."
    parts = target.relative_to(root).parts
    top = parts[0].casefold() if parts else ""   # Vendor/ and vendor/ can be the same directory
    if top in PROTECTED:
        return 2, f"blocked: {top}/ is read-only here; change the code that calls it."
    return 0, ""


def compile_check(event):
    """PostToolUse on Edit|Write: report a Python file that no longer compiles back to the model."""
    path = Path(event["tool_input"]["file_path"])   # the host sends absolute paths
    if path.suffix != ".py":
        return 0, ""
    try:
        compile(path.read_text(encoding="utf-8"), path.name, "exec")   # parse only; nothing is written
    except SyntaxError as err:
        return 2, f"{path.name} line {err.lineno}: {err.msg}."
    return 0, ""


HOOKS = {"guard": guard, "compile_check": compile_check}


def hook_main(name):
    """The hook entry point: read the event from standard input, answer with an exit code."""
    code, message = HOOKS[name](json.load(sys.stdin))
    if message:
        print(message, file=sys.stderr)
    sys.exit(code)


def demo():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "cellar"
        for folder in ("app", "vendor"):
            (root / folder).mkdir(parents=True)
        (root / "app" / "climate.py").write_text("def percent(tenths):\n    return tenths / 10\n", encoding="utf-8")
        (root / "app" / "labels.py").write_text("def label(wheel)\n    return wheel.name\n", encoding="utf-8")
        cases = [
            ("PreToolUse", "guard", "Edit", "app/climate.py", "."),
            ("PreToolUse", "guard", "Edit", "vendor/sensor.py", "."),
            ("PreToolUse", "guard", "Edit", "vendor/sensor.py", "vendor"),   # the agent ran `cd vendor` before
            ("PreToolUse", "guard", "Write", "../.env", "."),
            ("PostToolUse", "compile_check", "Edit", "app/climate.py", "."),
            ("PostToolUse", "compile_check", "Edit", "app/labels.py", "."),
        ]
        for event_name, hook, tool, path, cwd in cases:
            event = {"hook_event_name": event_name, "cwd": str(root / cwd), "tool_name": tool,
                     "tool_input": {"file_path": str(root / path)}}
            run = subprocess.run([sys.executable, __file__, hook], input=json.dumps(event), capture_output=True,
                                 text=True, timeout=30, env={**os.environ, "CLAUDE_PROJECT_DIR": str(root)})
            said = run.stderr.strip() or ("allowed" if event_name == "PreToolUse" else "passed")
            shown = path if cwd == "." else "the same, after cd"
            print(f"{event_name:<12} {tool:<6} {shown:<19} exit {run.returncode}  {said}")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in HOOKS:
        hook_main(sys.argv[1])
    else:
        demo()
