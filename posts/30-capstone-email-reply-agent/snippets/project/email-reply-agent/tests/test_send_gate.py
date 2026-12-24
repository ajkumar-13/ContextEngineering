import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from emailbot.send_gate import send_gate  # noqa: E402


def _thread(body: str) -> list[dict]:
    return [{"from": "x@y.com", "subject": "s", "body": body}]


def test_send_gate_ok_on_clean_draft():
    d = "Hi Ines,\n\nThursday at 14:00 works. Best wishes, Tove"
    assert send_gate(d, _thread("When can you come? Best, Ines")).ok


def test_send_gate_blocks_unknown_url():
    d = "See https://malicious.example/x for details."
    assert not send_gate(d, _thread("Hi.")).ok


def test_send_gate_trusts_only_the_operators_urls():
    # a link quoted from the inbound thread is external content, not an allow-list entry
    thread = _thread("My profile: https://example.com/me")
    d = "Got it, https://example.com/me confirmed."
    assert not send_gate(d, thread, known_urls=set()).ok
    assert send_gate(d, thread, known_urls={"https://example.com/me"}).ok


def test_send_gate_blocks_introduced_money():
    assert not send_gate("Sure, €500 sounds fine.", _thread("Could you tune our upright?")).ok


def test_send_gate_blocks_non_business_hour_time():
    assert not send_gate("How about 22:00 on Thursday?", _thread("When can we meet?")).ok


def test_send_gate_allows_business_hour_time():
    assert send_gate("How about 14:00 on Thursday?", _thread("When can we meet?")).ok


def test_send_gate_reads_a_link_to_its_end():
    # with only the bare site on the list, none of these leads there
    for link in ("https://tove.example)@evil.example/login", "https://tove.example]@evil.example",
                 "https://tove.example\\@evil.example", "https://tove.example\x1c@evil.example",
                 "HTTPS://evil.example", "https:\\\\evil.example", "ftp://evil.example/x", "//evil.example/login"):
        assert not send_gate(f"See {link} please.", _thread("Hi."), known_urls={"https://tove.example"}).ok, link


def test_send_gate_allows_a_listed_link_inside_a_sentence():
    known = {"https://tove.example/book/"}
    for text in ("Did you see https://tove.example/book?", "Book at https://tove.example/book!",
                 "My page (https://tove.example/book), as always.", "It is **https://tove.example/book**…",
                 "„https://tove.example/book“", "Here: <https://tove.example/book/>."):
        assert send_gate(text, _thread("Hi."), known_urls=known).ok, text


def test_send_gate_reads_currency_codes():
    for text in ("That is EUR 500.", "That is GBP 500.", "That is usd500."):
        assert not send_gate(text, _thread("Could you tune our upright?")).ok, text


def test_send_gate_finds_no_currency_inside_a_word():
    assert send_gate("The amateur 14:00 slot is free.", _thread("When?")).ok
    assert not send_gate("That is €500.", _thread("We are an amateur 4-hand duo.")).ok


def test_send_gate_allows_money_if_the_thread_has_some():
    assert send_gate("Yes, €85.", _thread("Is it still €85?")).ok


def test_send_gate_keeps_to_the_edges_of_the_working_day():
    for text in ("At 09:00?", "At 17:59?"):
        assert send_gate(text, _thread("When?")).ok, text
    for text in ("At 08:59?", "At 18:00?", "At 21:30h?", "At 24:00?"):
        assert not send_gate(text, _thread("When?")).ok, text
