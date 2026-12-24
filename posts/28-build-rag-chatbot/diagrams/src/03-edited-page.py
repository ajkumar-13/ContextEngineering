"""Post 28, Section 3: one page on disk, and the two versions of it that the index holds after an edit.

The two sentences and the number of records are read from what offline_core.py prints, which runs the build's own
ingest_path on the page before and after the edit, and asserted. "June" is part of the post's invented story.
"""
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r"C:\Users\admin\Desktop\series-standard\tools")
from figkit import Figure, Box  # noqa: E402

POST = Path(__file__).resolve().parents[2]
ROOT = POST.parents[1]
BODY = (POST / "index.md").read_text(encoding="utf-8")
PAGE = (POST / "snippets" / "project" / "rag-chatbot" / "data" / "corpus" / "hire.md").read_text(encoding="utf-8")
OUT = subprocess.run([sys.executable, str(POST / "snippets" / "offline_core.py")], cwd=ROOT, capture_output=True,
                     text=True, encoding="utf-8", check=True).stdout

assert re.search(r"the edited page:\s+1 new chunk,\s+2 in the index", OUT)
OLD, NEW = re.findall(r"\[Document: hire\] \.\.\. (.+)", OUT)
assert OLD == "A swap to a larger size is free at any time." and NEW.startswith("The exchange costs 15 euros")
assert "exchange costs 15 euros" in " ".join(PAGE.split()) and "swap" not in PAGE
for phrase in ("No line of the program ever deletes one", "*The file has one rule, and the index has two.", OLD):
    assert phrase in BODY, phrase

desc = ("On the left, the file hire.md on disk after the edit in June. It holds one rule: the exchange costs 15 euros. "
        "On the right, the index holds two records, each tagged [hire]. The older one says: a swap to a larger size is "
        "free at any time. It is no longer in the file. The newer one says: the exchange costs 15 euros. An arrow leads "
        "from the file to the newer record only. A search can find both.")

fig = Figure("03-edited-page", "One page on disk, two versions in the index", desc,
             subtitle="The page about hire after its edit in June. Ingestion added a record and removed none.",
             height=540, data_w=True)

fig.text(40, 128, "On disk: hire.md", "head")
page = Box(40, 328, 320, 112)
fig.card(page.x, page.y, page.w, page.h, heading="Today's page", lines=["The exchange costs", "15 euros."])

fig.text(520, 128, "In the index: two records", "head")
old = Box(520, 160, 400, 112)
new = Box(520, 328, 400, 112)
fig.fill(old, "turn-soft", radius=8, fit=False)
fig.outline(old, "turn", radius=8, width=2.5)
fig.fill(new, "turn-soft", radius=8, fit=False)
fig.outline(new, "turn-line", radius=8)
for box, line, when in ((old, "A swap is free at any time.", "stored before June, no longer in the file"),
                        (new, "The exchange costs 15 euros.", "stored in June")):
    fig.text(box.x + 16, box.y + 32, "[hire]", "code")
    fig.text(box.x + 16, box.y + 62, line, "label")
    fig.text(box.x + 16, box.y + 92, when, "note")
fig.arrow((page.right, new.cy), (new.x, new.cy))
fig.text(page.right + 32, new.cy - 12, "ingested", "note")

fig.caption("A search can find both, and an answer cites either one as [hire].")
fig.write()
