#!/usr/bin/env python3
"""Diff two snapshots (pinned vs refreshed): PRs added/removed, outcome changes, review rows
added/removed, thread-field coverage. Offline and deterministic: reads only the two dirs.
Usage: snapdiff.py OLD_DIR NEW_DIR OUT.json   (NEW_DIR "none" writes an empty diff)
"""
import json, os, sys

old, new, out = sys.argv[1:4]


def load(d):
    led = json.load(open(f"{d}/pr-ledger.json"))
    prs = {f"{p['repo']}#{p['num']}": p for p in led["prs"] if not p["own"]}
    rows = [json.loads(l) for l in open(f"{d}/reviews.jsonl")]
    return led["generated"], prs, rows


def rkey(r): return (r["repo"], r["pr"], r["who"], r["kind"], r["at"] or "", r["path"] or "", r["body"] or "")


if new == "none" or not os.path.isdir(new):
    d = dict(old=os.path.basename(old.rstrip("/")), new=None)
else:
    go, po, ro = load(old); gn, pn, rn = load(new)
    ko, kn = {rkey(r) for r in ro}, {rkey(r) for r in rn}
    inl = [r for r in rn if r["kind"] == "inline"]
    d = dict(old=os.path.basename(old.rstrip("/")), new=os.path.basename(new.rstrip("/")),
             old_generated=go, new_generated=gn, old_prs=len(po), new_prs=len(pn),
             prs_added=sorted(set(pn) - set(po)), prs_removed=sorted(set(po) - set(pn)),
             bucket_changes=sorted([k, po[k]["bucket"], pn[k]["bucket"]] for k in set(po) & set(pn) if po[k]["bucket"] != pn[k]["bucket"]),
             old_rows=len(ro), new_rows=len(rn), rows_added=len(kn - ko), rows_removed=len(ko - kn),
             new_inline=len(inl), new_inline_with_thread=sum(1 for r in inl if r.get("thread_id")),
             new_inline_resolved=sum(1 for r in inl if r.get("resolved") is True))
json.dump(d, open(out, "w"), indent=1, sort_keys=True, ensure_ascii=False)
print(f"snapdiff: {d.get('old')} vs {d.get('new')}")
