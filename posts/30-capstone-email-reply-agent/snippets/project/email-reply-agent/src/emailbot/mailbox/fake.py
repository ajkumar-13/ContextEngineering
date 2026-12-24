"""Disk-backed mailbox for offline development.

Layout:
  data/inbox/   *.json   each file = one thread  [{from, subject, body}, ...]
  data/drafts/  written by the agent
  data/state.json  how many messages of each thread have been handled
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


def _header_value(value) -> str:
    """The value as JSON on one line. A line break in a subject could otherwise add a "send_gate: ok" of its own."""
    if isinstance(value, str):
        value = " ".join(value.split())
    return json.dumps(value, ensure_ascii=False)


class FakeMailbox:
    def __init__(self) -> None:
        self.root = Path(os.environ.get("EMAILBOT_DATA_DIR", "data"))
        self.inbox = self.root / "inbox"
        self.drafts = self.root / "drafts"
        self.state_file = self.root / "state.json"
        self.unreadable = 0
        self.drafts.mkdir(parents=True, exist_ok=True)
        self.inbox.mkdir(parents=True, exist_ok=True)

    def _processed(self) -> dict:
        """Thread id -> number of messages handled. A ledger that lists ids only gives None for each."""
        if not self.state_file.exists():
            return {}
        processed = json.loads(self.state_file.read_text(encoding="utf-8"))["processed"]
        return dict.fromkeys(processed) if isinstance(processed, list) else processed

    def _save(self, processed: dict) -> None:
        # write a second file and swap it in, so that a crash never leaves half a ledger
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps({"processed": processed}, indent=2), encoding="utf-8")
        os.replace(tmp, self.state_file)

    def list_new_threads(self) -> list[dict]:
        processed = self._processed()
        self.unreadable = 0
        out: list[dict] = []
        for p in sorted(self.inbox.glob("*.json")):
            tid = p.stem
            try:
                messages = json.loads(p.read_text(encoding="utf-8-sig"))   # some editors put a mark in front
                n = len(messages)
            except Exception as e:   # perhaps half written; the other files can still be read
                self.unreadable += 1
                print(f"  {p.name} cannot be read, skipped: {e!r}")
                continue
            if tid in processed and processed[tid] is None:
                # without a count, nobody knows what is new: draft nothing twice, and say so
                print(f"  {tid}: handled before, no count kept; its {n} message(s) are taken as handled")
                processed[tid] = n
                self._save(processed)
            if n > processed.get(tid, 0):
                out.append({"id": tid, "messages": messages})
        return out

    def mark_processed(self, thread: dict) -> None:
        # count the messages that were read, not those in the file: one may have arrived in the meantime
        processed = self._processed()
        processed[thread["id"]] = len(thread["messages"])
        self._save(processed)

    def write_draft(self, thread_id: str, body: str, meta: dict) -> str:
        ts = int(time.time())
        path = self.drafts / f"{ts}__{thread_id}.md"
        header = "\n".join(f"{k}: {_header_value(v)}" for k, v in meta.items())
        path.write_text(f"---\n{header}\n---\n\n{body}\n", encoding="utf-8")
        return str(path)
