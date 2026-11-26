#!/usr/bin/env python3
"""Blind second-labeller packet: the 40 gold findings as id + repo#PR + verbatim finding text, no
labels, no reviewer type, plus the taxonomy and labelling conventions copied from SCHEMA.md §3.3.
Writes gold/blind-packet.md (all of it) and gold/blind-packet-NN.md chunks, each < 3500 chars.
Text = the finding text in out/findings.jsonl (extract caps it at 1500 chars; marked when cut).
Deterministic: items in gold-file order, no clock.
"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("OBS_OUT", f"{ROOT}/out")
LIMIT = 3500
gold = [json.loads(l) for l in open(f"{ROOT}/gold/gold-40.jsonl")]
F = {f["id"]: f for f in (json.loads(l) for l in open(f"{OUT}/findings.jsonl"))}
schema = open(f"{ROOT}/SCHEMA.md").read()
m = re.search(r"### 3\.3.*?\n(\| class \| meaning \|.*?)\n### 3\.4", schema, re.S)
tax = m.group(1).strip()
classes = re.findall(r"^\| ([a-z-]+) \|", tax, re.M)

HEAD = f"""# Blind labelling packet: contrib-observatory gold-40 (part 01: instructions)

You are the second labeller. Label each finding with exactly ONE class from the taxonomy below.
Do not look up the original labels or the classifier output. Each finding is a reviewer's comment
on a pull request (Lean / code). Judge only the text.

Answer format, one line per finding, nothing else (header optional):

    id,label

e.g. `0418c8db732b,docs`. Allowed labels: {", ".join(classes)}.
Items are in parts 02 onward; 40 items in total.

## Taxonomy (SCHEMA.md §3.3, verbatim)

{tax}
"""


def item(g):
    f = F.get(g["id"]); t = f["text"] if f else g["text"]
    cut = f is not None and len(t) >= 1500
    return f"### {g['id']}  ({g['repo']}#{g['pr']})\n\n" + "\n".join("> " + l for l in t.splitlines()) + \
        ("\n> [text cut at 1500 chars by the extractor]" if cut else "") + "\n"


items = [item(g) for g in gold]
whole = HEAD + "\n## Findings\n\n" + "\n".join(items)
open(f"{ROOT}/gold/blind-packet.md", "w").write(whole)

for old in os.listdir(f"{ROOT}/gold"):
    if re.fullmatch(r"blind-packet-\d\d\.md", old): os.remove(f"{ROOT}/gold/{old}")
chunks, cur = [HEAD], ""
for it in items:
    if cur and len(cur) + len(it) + 1 > LIMIT - 100:  # 100 = room for the part header
        chunks.append(cur); cur = ""
    cur += it + "\n"
if cur: chunks.append(cur)
for i, ch in enumerate(chunks, 1):
    body = ch if i == 1 else f"# Blind labelling packet part {i:02d}/{len(chunks):02d}: findings (taxonomy: part 01)\n\n" + ch
    assert len(body) < LIMIT, (i, len(body))
    open(f"{ROOT}/gold/blind-packet-{i:02d}.md", "w").write(body)
print(f"blind packet: {len(items)} items, {len(chunks)} chunks, max {max(len(c) for c in chunks)} chars")
