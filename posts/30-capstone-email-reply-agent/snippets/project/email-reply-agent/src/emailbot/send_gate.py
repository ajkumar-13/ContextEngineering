"""Send gate: three checks in plain code, with no model.

Only known links, no new money, no time outside working hours. The runner calls the gate on every new draft.
A deployment calls it again on the text that the person has approved, just before sending.
The list of known links is the operator's (EMAILBOT_KNOWN_URLS or the known_urls argument). A link in an
incoming email is external text, and quoting it does not make it safe.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

# A link is whatever has two slashes, with or without a scheme, and it runs to the next blank. A pattern that
# ends the link at a bracket would read https://known.example)@evil.example as a link to known.example.
URL_RE = re.compile(r"(?:[a-z][a-z0-9+.-]{0,20}:)?[/\\]{2}[^ \t\r\n]+", re.IGNORECASE)
URL_END = "/.,;:!?)]}>\"'’”“»…*"   # what may follow a link in a sentence
MONEY_RE = re.compile(r"(?:[$₹€£]|\b(?:USD|EUR|GBP|INR))\s*\d", re.IGNORECASE)
TIME_RE = re.compile(r"(?<!\d)([01]?\d|2[0-4]):([0-5]\d)(?!\d)")
BUSINESS_START_H = int(os.environ.get("EMAILBOT_BUSINESS_START_H", "9"))
BUSINESS_END_H = int(os.environ.get("EMAILBOT_BUSINESS_END_H", "18"))


def known_urls_from_env() -> set[str]:
    """The operator's allow-list: comma-separated URLs in EMAILBOT_KNOWN_URLS."""
    raw = os.environ.get("EMAILBOT_KNOWN_URLS", "")
    return {u.strip() for u in raw.split(",") if u.strip()}


@dataclass(frozen=True)
class SendDecision:
    ok: bool
    reason: str = ""

    @classmethod
    def OK(cls) -> "SendDecision":
        return cls(True)

    @classmethod
    def BLOCK(cls, reason: str) -> "SendDecision":
        return cls(False, reason)


def send_gate(draft_body: str, thread: list[dict], *, known_urls: set[str] | None = None) -> SendDecision:
    body = draft_body or ""
    thread_text = "\n".join(m.get("body", "") for m in thread)

    # 1. URL allow-list: only the operator's links; a link quoted from the thread is not trusted
    allowed = {u.rstrip(URL_END) for u in (known_urls if known_urls is not None else known_urls_from_env())}
    for url in URL_RE.findall(body):
        if url.rstrip(URL_END) not in allowed:
            return SendDecision.BLOCK(f"unknown_url:{url.rstrip(URL_END)}")

    # 2. No new monetary terms
    if MONEY_RE.search(body) and not MONEY_RE.search(thread_text):
        return SendDecision.BLOCK("introduced_monetary_term")

    # 3. No times outside business hours
    for h_str, _ in TIME_RE.findall(body):
        h = int(h_str)
        if h < BUSINESS_START_H or h >= BUSINESS_END_H:
            return SendDecision.BLOCK(f"non_business_hour:{h:02d}")

    return SendDecision.OK()
