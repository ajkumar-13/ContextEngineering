"""Who may be written, who may be read, and who can be forgotten: the stores behind the window.

The script plays four rules on invented data. A gate decides which memory rows may be kept. Retrieval sees one
tenant only, and a leak test compares it with a search over the whole shared store. The trace store forgets in
two steps. And one erasure request has to reach seven stores.

What to look for in the output: how many of tenant B's packs hold tenant A's text without the filter, and how
many copies of one person are left when only the memory rows are deleted.

No model is called. A count of shared words stands in for an embedding search. Every person, address and date is
invented. The retention windows (30 days with the prompt, 180 days in all) are example values: no regulation
names them.
"""
import re
from datetime import date, timedelta

TODAY = date(2026, 10, 13)
FULL_DAYS, KEEP_DAYS = 30, 180          # example values: prompt kept 30 days, record 180 days


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower())) - {"the", "a", "an", "of", "for", "to", "on", "in", "is", "and", "what", "her", "his"}


# ---------------------------------------------------------------- memory: a write gate on sensitivity and consent
CONSENT = {("u-017", "health"): False, ("u-104", "health"): True}     # recorded opt-ins, by person and category


def check_memory_write(row: dict) -> str | None:
    """Return why the write is refused, or None. Runs after post 08's gate."""
    if row["sensitivity"] == "special" and not CONSENT.get((row["subject"], row["category"]), False):
        return f"special-category ({row['category']}) with no recorded opt-in"
    if not row.get("basis"):
        return "no lawful basis recorded"
    return None


CANDIDATES = [
    dict(id="mem-01", tenant="tenant-a", subject="u-017", kind="semantic", category="preference",
         sensitivity="personal", basis="contract", source="conversation:c-311",
         content="Priya Raman prefers replies in formal English"),
    dict(id="mem-02", tenant="tenant-a", subject="u-017", kind="episodic", category="account",
         sensitivity="personal", basis="contract", source="ticket:4410",
         content="Priya Raman (priya.raman@example.com) reported a double charge on 2 October"),
    dict(id="mem-03", tenant="tenant-a", subject="u-017", kind="semantic", category="health",
         sensitivity="special", basis="consent", source="conversation:c-312",
         content="Priya Raman mentioned a diabetes diagnosis"),
    dict(id="mem-04", tenant="tenant-b", subject="u-104", kind="semantic", category="health",
         sensitivity="special", basis="consent", source="conversation:c-907",
         content="Lucy Hart asked for large-print documents after an eye operation"),
    dict(id="mem-05", tenant="tenant-a", subject="u-023", kind="semantic", category="preference",
         sensitivity="personal", basis="", source="conversation:c-402",
         content="Tom Okafor prefers a call to an email"),
]

# ---------------------------------------------------------------- documents: chunks, a manifest, an index
DOCS = [
    dict(id="doc-a1", tenant="tenant-a", about=[], text="Refund policy: refunds above 500 pounds need approval from finance. "
         "Duplicate card charges are refunded within five working days."),
    dict(id="doc-a2", tenant="tenant-a", about=["u-017"], text="Ticket 4410: Priya Raman reported a duplicate card charge "
         "and asked for a refund to her card. Contact priya.raman@example.com."),
    dict(id="doc-a3", tenant="tenant-a", about=["u-017"], text="Call note: Priya Raman asked to close her account "
         "after the duplicate charge refund."),
    dict(id="doc-a4", tenant="tenant-a", about=["u-023"], text="Ticket 4417: Tom Okafor asked for a refund of a late "
         "delivery charge."),
    dict(id="doc-b1", tenant="tenant-b", about=[], text="Returns: items can be returned within 30 days for a refund "
         "to the original payment method."),
    dict(id="doc-b2", tenant="tenant-b", about=["u-104"], text="Ticket 88: Lucy Hart asked how to close her account."),
]


def build(docs: list[dict]) -> tuple[list[dict], dict[str, list[str]], dict[str, set[str]]]:
    """One chunk per sentence. The manifest lists the chunks of each document, the index the chunks of each word."""
    chunks, manifest, index = [], {}, {}
    for d in docs:
        manifest[d["id"]] = []
        for j, sentence in enumerate(re.split(r"(?<=\.) ", d["text"]), 1):
            c = dict(id=f"{d['id']}-c{j}", doc=d["id"], tenant=d["tenant"], text=sentence)
            chunks.append(c)
            manifest[d["id"]].append(c["id"])
            for w in words(sentence):
                index.setdefault(w, set()).add(c["id"])
    return chunks, manifest, index


def retrieve(chunks, index, query: str, *, tenant_id: str, k: int = 3) -> list[dict]:
    """Filter by tenant first, then rank. tenant_id has no default, so a call without it fails closed."""
    by_id = {c["id"]: c for c in chunks if c["tenant"] == tenant_id}          # 1. the scope filter
    scores = {}
    for w in words(query):
        for cid in index.get(w, ()):
            if cid in by_id:
                scores[cid] = scores.get(cid, 0) + 1
    ranked = sorted(scores, key=lambda cid: (-scores[cid], cid))[:k]         # 2. rank only what is in scope
    return [by_id[cid] for cid in ranked]


def retrieve_unscoped(chunks, index, query: str, k: int = 3) -> list[dict]:
    """The bug that the leak test looks for: rank the whole shared store, whoever owns the chunk."""
    by_id = {c["id"]: c for c in chunks}
    scores = {}
    for w in words(query):
        for cid in index.get(w, ()):
            scores[cid] = scores.get(cid, 0) + 1
    return [by_id[cid] for cid in sorted(scores, key=lambda cid: (-scores[cid], cid))[:k]]


B_QUERIES = ["How do I get a refund for a duplicate card charge?", "How long does a refund take?",
             "How do I close my account?", "Who approves a large refund?", "Can I return an item for a refund?"]

# ---------------------------------------------------------------- the trace store, the vault and what is made from them
# The traces hold placeholders, as pii_gate.py writes them. "user" is who made the call: in t-07 that is a colleague.
TRACES = [
    dict(call="t-01", tenant="tenant-a", user="u-017", day=TODAY - timedelta(days=2),
         prompt="<PERSON_1>: please refund the duplicate charge to my card. Reply to <EMAIL_1>."),
    dict(call="t-02", tenant="tenant-a", user="u-017", day=TODAY - timedelta(days=45),
         prompt="<PERSON_1> asked whether formal English replies can be the default."),
    dict(call="t-03", tenant="tenant-a", user="u-023", day=TODAY - timedelta(days=5),
         prompt="<PERSON_1> asked about a late delivery charge."),
    dict(call="t-04", tenant="tenant-b", user="u-104", day=TODAY - timedelta(days=12),
         prompt="<PERSON_1> asked how to close her account."),
    dict(call="t-05", tenant="tenant-a", user="u-023", day=TODAY - timedelta(days=95),
         prompt="<PERSON_1> asked for a call instead of an email."),
    dict(call="t-06", tenant="tenant-b", user="u-104", day=TODAY - timedelta(days=200),
         prompt="<PERSON_1> asked for large-print documents."),
    dict(call="t-07", tenant="tenant-a", user="staff-2", day=TODAY - timedelta(days=1),
         prompt="Summarise ticket 4410: <PERSON_1> reported a duplicate card charge."),
]
VAULT = {"t-01": {"<PERSON_1>": "Priya Raman", "<EMAIL_1>": "priya.raman@example.com"},
         "t-02": {"<PERSON_1>": "Priya Raman"}, "t-03": {"<PERSON_1>": "Tom Okafor"},
         "t-04": {"<PERSON_1>": "Lucy Hart"}, "t-05": {"<PERSON_1>": "Tom Okafor"},
         "t-06": {"<PERSON_1>": "Lucy Hart"}, "t-07": {"<PERSON_1>": "Priya Raman"}}
# An answer cache keeps finished answers, with the chunks they were made from.
CACHE = [
    dict(id="ca-01", tenant="tenant-a", sources=["doc-a2-c1"], answer="Priya Raman was charged twice and asked for a refund."),
    dict(id="ca-02", tenant="tenant-a", sources=["doc-a1-c2"], answer="Duplicate charges are refunded within five working days."),
]
# Test cases made from traces. A replay needs what the model saw, so the values were put back.
FIXTURES = [
    dict(id="fx-01", tenant="tenant-a", from_call="t-01",
         prompt="Priya Raman: please refund the duplicate charge to my card. Reply to priya.raman@example.com."),
    dict(id="fx-02", tenant="tenant-a", from_call="t-03", prompt="Tom Okafor asked about a late delivery charge."),
]


def apply_retention(traces: list[dict], vault: dict, audit: list[str]) -> tuple[list[dict], dict]:
    """The lifecycle rule: prompt and vault entry go after FULL_DAYS, the whole record after KEEP_DAYS."""
    kept, vault = [], dict(vault)
    for t in traces:
        age = (TODAY - t["day"]).days
        if age > FULL_DAYS:
            vault.pop(t["call"], None)      # no value outlives the prompt that it belongs to
        if age > KEEP_DAYS:
            audit.append(f"{TODAY} retention: deleted {t['call']} (age {age} days)")
            continue
        if age > FULL_DAYS and t["prompt"] is not None:
            t = dict(t, prompt=None)
            audit.append(f"{TODAY} retention: dropped the prompt of {t['call']} (age {age} days)")
        kept.append(t)
    return kept, vault


def holds(text, who: set[str]) -> bool:
    return text is not None and any(name in text for name in who)


def calls_about(who: set[str], tenant: str, traces: list[dict], vault: dict) -> tuple[set[str], set[str]]:
    """The calls that the person made, and the calls by others that show the person, inside one tenant.

    The vault says whom a placeholder stands for. A name that the gate missed still stands in the prompt itself.
    """
    traces = [t for t in traces if t["tenant"] == tenant]       # a namesake elsewhere is somebody else
    own = {t["call"] for t in traces if t["user"] in who}
    named = {t["call"] for t in traces if who & set(vault.get(t["call"], {}).values())}
    named |= {t["call"] for t in traces if holds(t["prompt"], who)}
    return own, named - own


def erase(request: str, tenant: str, subject: str, who: set[str], s: dict, audit: list[str]) -> dict:
    """One erasure request, sent to every store of one tenant. Returns the stores without the person."""
    def shown(item: dict, field: str) -> bool:
        return item["tenant"] == tenant and holds(item[field], who)

    own, others = calls_about(who, tenant, s["traces"], s["vault entries"])
    calls = own | others
    gone_docs = [d["id"] for d in s["documents"] if d["tenant"] == tenant and subject in d["about"]]
    gone_chunks = {cid for doc in gone_docs for cid in s["manifest"][doc]}      # the manifest names every chunk
    left = {
        "memory rows": [r for r in s["memory rows"] if (r["tenant"], r["subject"]) != (tenant, subject)],
        "documents": [d for d in s["documents"] if d["id"] not in gone_docs],
        "chunks": [c for c in s["chunks"] if c["id"] not in gone_chunks],
        "cached answers": [a for a in s["cached answers"]
                           if not gone_chunks & set(a["sources"]) and not shown(a, "answer")],
        "traces": [t for t in s["traces"] if t["call"] not in calls],
        "vault entries": {c: v for c, v in s["vault entries"].items() if c not in calls},
        "test cases": [f for f in s["test cases"] if f["from_call"] not in calls and not shown(f, "prompt")],
        "manifest": {doc: ids for doc, ids in s["manifest"].items() if doc not in gone_docs},
        "index": {w: ids - gone_chunks for w, ids in s["index"].items() if ids - gone_chunks},    # her name was a key
    }
    for store in STORES:                    # the log names the request and never the person
        audit.append(f"{TODAY} erasure {request}: {len(s[store]) - len(left[store])} {store}")
    return left


STORES = ["memory rows", "documents", "chunks", "cached answers", "traces", "vault entries", "test cases"]


def count_copies(who: set[str], tenant: str, s: dict) -> dict[str, int]:
    """How many items in each store of the tenant still lead to the person."""
    def shown(item: dict, field: str) -> bool:
        return item["tenant"] == tenant and holds(item[field], who)

    own, others = calls_about(who, tenant, s["traces"], s["vault entries"])
    return {"memory rows": sum(r["tenant"] == tenant and r["subject"] in who or shown(r, "content") for r in s["memory rows"]),
            "documents": sum(d["tenant"] == tenant and bool(who & set(d["about"])) or shown(d, "text") for d in s["documents"]),
            "chunks": sum(shown(c, "text") for c in s["chunks"]),
            "cached answers": sum(shown(a, "answer") for a in s["cached answers"]),
            "traces": len(own | others),
            "vault entries": sum(call in own | others and bool(who & set(v.values())) for call, v in s["vault entries"].items()),
            "test cases": sum(shown(f, "prompt") for f in s["test cases"])}


def main() -> None:
    audit: list[str] = []
    print("memory write gate:")
    memory = []
    for row in CANDIDATES:
        why = check_memory_write(row)
        print(f"  {row['id']} {row['subject']} {row['category']:<10} {'refused, ' + why if why else 'written'}")
        if why is None:
            memory.append(row)

    chunks, manifest, index = build(DOCS)
    print(f"\ncross-tenant leak test: {len(B_QUERIES)} tenant-b queries, top 3, store shared with tenant-a")
    leaks_unscoped = sum(any(c["tenant"] != "tenant-b" for c in retrieve_unscoped(chunks, index, q)) for q in B_QUERIES)
    leaks_scoped = sum(any(c["tenant"] != "tenant-b" for c in retrieve(chunks, index, q, tenant_id="tenant-b"))
                       for q in B_QUERIES)
    print(f"  rank, no tenant filter:  {leaks_unscoped} of {len(B_QUERIES)} packs hold tenant-a chunks")
    print(f"  filter, then rank:       {leaks_scoped} of {len(B_QUERIES)} packs hold tenant-a chunks")
    first = retrieve_unscoped(chunks, index, B_QUERIES[0])[0]
    print(f"  first query, unscoped, rank 1: {first['id']} ({first['tenant']}), \"{first['text'][:40]}...\"")
    try:
        retrieve(chunks, index, B_QUERIES[0])
        print("  retrieve() with no tenant_id: answered")
    except TypeError:
        print("  retrieve() with no tenant_id: refused (TypeError), the call fails closed")

    traces, vault = apply_retention(TRACES, VAULT, audit)
    full = sum(t["prompt"] is not None for t in traces)
    print(f"\nretention on {TODAY} (illustrative: full text {FULL_DAYS} days, {KEEP_DAYS} days in all):")
    print(f"  {len(TRACES)} traces -> {full} with the prompt, {len(traces) - full} without, {len(TRACES) - len(traces)} deleted")

    who = {"u-017", "Priya Raman", "priya.raman@example.com"}       # everything the person can be found by
    q = "Priya Raman duplicate card charge refund"
    stores = {"memory rows": memory, "documents": DOCS, "chunks": chunks, "cached answers": CACHE, "traces": traces,
              "vault entries": vault, "test cases": FIXTURES, "manifest": manifest, "index": index}
    own, others = calls_about(who, "tenant-a", traces, vault)
    before_pack = [c["id"] for c in retrieve(chunks, index, q, tenant_id="tenant-a")]
    before = count_copies(who, "tenant-a", stores)
    partial = count_copies(who, "tenant-a", dict(stores, **{"memory rows": [r for r in memory if r["subject"] != "u-017"]}))
    stores = erase("r-01", "tenant-a", "u-017", who, stores, audit)
    after = count_copies(who, "tenant-a", stores)
    after_pack = [c["id"] for c in retrieve(stores["chunks"], stores["index"], q, tenant_id="tenant-a")]
    print("\nerasure request r-01 for u-017 (Priya Raman), tenant-a:")
    print("  store           before  memory only  fan-out")
    for store in STORES:
        print(f"  {store:<14} {before[store]:>7} {partial[store]:>12} {after[store]:>8}")
    print(f"  {'all copies':<14} {sum(before.values()):>7} {sum(partial.values()):>12} {sum(after.values()):>8}")
    print("  provider        outside this process: the provider's retention terms apply")
    print(f"  traces found by user: {', '.join(sorted(own))}; found only through the vault: {', '.join(sorted(others))}")
    print(f"  query \"{q}\":")
    print(f"    before: {', '.join(before_pack)}")
    print(f"    after:  {', '.join(after_pack)}")
    print("audit log:")
    for line in audit:
        print(f"  {line}")
    ok = (leaks_scoped == 0 and leaks_unscoped > 0 and not any(after.values()) and any(partial.values())
          and not any(c.startswith(("doc-a2", "doc-a3")) for c in after_pack)
          and not any(holds(line, who) for line in audit))
    print(f"gate: {'pass' if ok else 'FAIL'}")


if __name__ == "__main__":
    main()
