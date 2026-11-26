#!/usr/bin/env python3
"""Per-PR metadata the ledger lacks: created_at, closed_at, body disclosure lines.
Cached: only PRs missing from raw/pr-meta.json are fetched (so reruns make no API calls).
Usage: fetch_meta.py LEDGER.json META.json
"""
import json, os, subprocess, sys
led, out = sys.argv[1], sys.argv[2]
meta = json.load(open(out)) if os.path.exists(out) else {}
for p in json.load(open(led))["prs"]:
    if p["own"]: continue
    k = f"{p['repo']}#{p['num']}"
    if k in meta: continue
    r = subprocess.run(["gh", "api", f"repos/{p['repo']}/pulls/{p['num']}"], capture_output=True, text=True)
    if r.returncode: print("  skip", k, r.stderr.strip()[:80]); continue
    d = json.loads(r.stdout)
    meta[k] = dict(created_at=d["created_at"], closed_at=d["closed_at"], merged_at=d["merged_at"],
                   additions=d["additions"], deletions=d["deletions"], changed_files=d["changed_files"],
                   body=(d.get("body") or "")[:6000])
    print("  fetched", k)
json.dump(dict(sorted(meta.items())), open(out, "w"), indent=1, sort_keys=True)
print(f"meta: {len(meta)} PRs -> {out}")
