"""End-to-end runner: poll mailbox -> triage -> draft -> send gate -> write."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from .draft import draft as draft_thread
from .mailbox import Mailbox, get_mailbox
from .replies import index_sent_folder
from .send_gate import known_urls_from_env, send_gate
from .triage import triage as triage_thread


def _handle(mb: Mailbox, t: dict) -> None:
    tid, msgs = t["id"], t["messages"]
    print(f"\nthread {tid}: {len(msgs)} message(s)")
    triage_out = triage_thread(msgs)
    print(f"  triage: {triage_out['bucket']} ({triage_out['reason']})")
    if triage_out["bucket"] != "reply_needed":
        mb.mark_processed(t)
        return

    drafted = draft_thread(msgs)
    body = drafted.get("draft")
    if not body:
        print(f"  drafter returned null: {drafted.get('reason','')}")
        mb.mark_processed(t)
        return

    decision = send_gate(body, msgs, known_urls=known_urls_from_env())
    meta = {
        "thread_id": tid,
        "from": msgs[-1]["from"],
        "subject": msgs[-1].get("subject", ""),
        "needs_attention": drafted.get("needs_attention", False),
        "suggested_label": drafted.get("suggested_label", ""),
        "send_gate": "ok" if decision.ok else f"BLOCK:{decision.reason}",
    }
    path = mb.write_draft(tid, body, meta)
    print(f"  draft written: {path}")
    if not decision.ok:
        print(f"  WARNING send gate would block: {decision.reason}")
    mb.mark_processed(t)


def run_once() -> int:
    """Handle every new thread once, and return how many failed."""
    data_dir = Path(os.environ.get("EMAILBOT_DATA_DIR", "data"))
    sent_folder = data_dir / "sent"
    if sent_folder.exists():
        n = index_sent_folder(sent_folder)
        if n:
            print(f"  indexed {n} new prior replies")

    mb = get_mailbox()
    threads = mb.list_new_threads()
    if not threads:
        print("no new threads.")

    failed = mb.unreadable
    for t in threads:
        try:
            _handle(mb, t)
        except Exception as e:   # one bad thread must not hold up the others; it stays new for the next run
            failed += 1
            print(f"  FAILED, will be tried again: {e!r}")
    return failed


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")   # a character that the console lacks is no reason to fail
    sys.exit(1 if run_once() else 0)           # so that a scheduler sees the failure
