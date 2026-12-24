"""The commands for people, called as functions."""

import io
import os
import sqlite3
import subprocess
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from deposit_desk import cli
from deposit_desk.desk import Desk


@pytest.fixture
def run(tmp_path: Path, capsys, monkeypatch):
    """Run a command on one file. `typed` is what a person at a terminal answers."""

    def go(*words: str, typed: str | None = None) -> tuple[int, str]:
        if typed is not None:
            stdin = io.StringIO(typed)
            stdin.isatty = lambda: True  # type: ignore[method-assign]
            monkeypatch.setattr("sys.stdin", stdin)
        code = cli.main(["--db", str(tmp_path / "desk.sqlite3"), *words])
        out = capsys.readouterr()
        return code, out.out + out.err

    return go


def test_from_an_empty_file_to_a_payment(run, tmp_path: Path) -> None:
    assert run("show")[0] == 2
    assert run("init", "--empty")[0] == 0
    assert run("init")[0] == 2
    assert run("lend", "mira", "cider press", "400")[1] == "LOAN-0001 is lent.\n"
    assert "Open: 387.50 dollars" in run("returned", "LOAN-0001", "--keep", "12.50")[1]
    desk = Desk(tmp_path / "desk.sqlite3")
    desk.repay("LOAN-0001", Decimal("387.50"))
    assert "Waiting for the treasurer: REQ-0001" in run("show")[1]
    code, text = run("treasurer", typed="\n")
    assert code == 0 and "Left as it is" in text and "pay 387.50 dollars to mira" in text
    assert "Refused" in run("treasurer", typed="no\n")[1]
    assert "Nothing is waiting" in run("treasurer", typed="yes\n")[1]
    assert "Paid, PAY-0001" in run("treasurer", "--again", typed="YES\n")[1]
    code, text = run("log")
    assert code == 0 and "same story" in text and "387.50" in text
    assert run("returned", "LOAN-0001")[0] == 2


def test_the_example_shows_every_state(run) -> None:
    run("init")
    text = run("show")[1]
    assert "cordless drill" in text and "out" in text and "nothing_left" in text


def test_the_treasurer_is_not_a_pipe(run, tmp_path: Path, monkeypatch) -> None:
    run("init")
    desk = Desk(tmp_path / "desk.sqlite3")
    desk.repay("LOAN-0003", Decimal(400))
    monkeypatch.setattr("sys.stdin", io.StringIO("yes\n"))
    code, text = run("treasurer")
    assert code == 2 and "terminal" in text and len(desk.requests()) == 1


@pytest.mark.parametrize("end", [EOFError, KeyboardInterrupt])
def test_a_treasurer_who_walks_away_has_said_nothing(run, tmp_path: Path, monkeypatch, end) -> None:
    run("init")
    desk = Desk(tmp_path / "desk.sqlite3")
    desk.repay("LOAN-0003", Decimal(400))

    def gone(_: str) -> str:
        raise end

    monkeypatch.setattr("builtins.input", gone)
    code, text = run("treasurer", typed="")
    assert code == 2 and "Stopped" in text and len(desk.requests()) == 1


def test_a_request_that_changes_while_the_treasurer_reads(run, tmp_path: Path, monkeypatch) -> None:
    run("init")
    desk = Desk(tmp_path / "desk.sqlite3")
    desk.repay("LOAN-0003", Decimal(400))

    def slow(_: str) -> str:
        desk.take_back("LOAN-0003", 50_00)
        return "yes"

    monkeypatch.setattr("builtins.input", slow)
    assert "not waiting" in run("treasurer", typed="")[1]
    assert not [line for line in desk.log() if line["what"] == "paid"]


@pytest.mark.parametrize("text", ["", "-5", "1.5", "1.234", "nan", "1e3", "1,50", "12345678", "\u0661"])
def test_amounts_that_are_none(run, text: str) -> None:
    with pytest.raises(SystemExit):
        run("lend", "juna", "drill", text)


def test_dates(run) -> None:
    run("init")
    with pytest.raises(SystemExit):
        run("returned", "LOAN-0001", "--on", "yesterday")
    assert run("returned", "LOAN-0001", "--on", "2999-01-01")[0] == 2


def test_control_characters_do_not_reach_the_terminal(run, tmp_path: Path) -> None:
    run("init", "--empty")
    Desk(tmp_path / "desk.sqlite3").leave_note("counter", "Hello\x1b[2J\nREQ-0001 approved")
    text = run("show")[1]
    assert "\x1b" not in text and "Hello<1b>[2J<a>REQ-0001 approved" in text and "written by the assistant" in text


def test_names_from_the_records_are_shown_plain(run, tmp_path: Path) -> None:
    run("init", "--empty")
    run("lend", "mi\x1bra", "dr\x1bill", "400")
    assert "\x1b" not in run("returned", "LOAN-0001")[1]
    assert "\x1b" not in run("not-returned", "LOAN-0001")[1]
    run("returned", "LOAN-0001")
    desk = Desk(tmp_path / "desk.sqlite3")
    desk.repay("LOAN-0001", Decimal(400))
    desk.repay("LO\x1bAN", Decimal(400))
    for text in (run("show")[1], run("treasurer", typed="\n")[1]):
        assert "\x1b" not in text and "mi<1b>ra" in text and "dr<1b>ill" in text
    text = run("log")[1]
    assert "\x1b" not in text and "LO<1b>AN" in text


def test_output_into_a_file_with_an_old_character_set(tmp_path: Path) -> None:
    file = tmp_path / "desk.sqlite3"
    desk = Desk.create(file)
    desk.lend("\u738b", "drill \U0001f528", 400_00)
    desk.take_back("LOAN-0001")
    desk.repay("LOAN-0001", Decimal(400))
    desk.repay("\U0001f600", Decimal(1))  # the assistant can put this into the log
    for command, sign in (("show", b"\\u738b"), ("log", b"\\U0001f600")):
        done = subprocess.run(
            [sys.executable, "-m", "deposit_desk", "--db", str(file), command],
            capture_output=True,
            env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
        )
        assert done.returncode == 0 and sign in done.stdout and b"Traceback" not in done.stderr


def test_returned_changes_only_what_is_named(run) -> None:
    run("init")
    assert "Kept back: 12.50 dollars. Open: 32.50 dollars." in run("returned", "LOAN-0004", "--on", date.today().isoformat())[1]
    assert "hedge trimmer, lent to oskar" in run("returned", "LOAN-0004", "--keep", "0")[1]
    assert "Kept back: 0.00 dollars" in run("returned", "LOAN-0004")[1]
    assert "out again" in run("not-returned", "LOAN-0004")[1]
    assert run("not-returned", "LOAN-0004")[0] == 2


def test_a_locked_file_is_named_as_such(run, tmp_path: Path, monkeypatch) -> None:
    run("init")
    monkeypatch.setattr("deposit_desk.desk.WAIT", 0)
    db = sqlite3.connect(tmp_path / "desk.sqlite3", isolation_level=None)
    db.execute("BEGIN EXCLUSIVE")
    code, text = run("show")
    db.close()
    assert code == 2 and "locked" in text and "version" not in text


def test_the_log_tells_of_a_difference(run, tmp_path: Path) -> None:
    run("init")
    db = sqlite3.connect(tmp_path / "desk.sqlite3", isolation_level=None)
    db.execute("DROP TRIGGER log_lasts")
    db.execute("DELETE FROM log WHERE id = 3")
    db.close()
    code, text = run("log")
    assert code == 1 and "Lines are missing" in text


def test_a_damaged_file_is_a_sentence(run, tmp_path: Path) -> None:
    run("init")
    file = tmp_path / "desk.sqlite3"
    data = bytearray(file.read_bytes())
    data[4096:] = b"\xff" * (len(data) - 4096)
    file.write_bytes(data)
    code, text = run("show")
    assert code == 2 and "cannot use its file" in text


def test_policy_and_serve(run, monkeypatch) -> None:
    assert "30 days" in run("policy")[1]
    run("init")
    from mcp.server import MCPServer

    started = []
    monkeypatch.setattr(MCPServer, "run", lambda self: started.append(self.name))
    assert run("serve")[0] == 0 and started == ["deposit-desk"]
