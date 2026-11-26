#!/usr/bin/env python3
"""Look for a structured AI-declaration field in TauCeti PR bodies (cached raw only)."""
import json, glob, os, re, collections
HERE = os.path.dirname(os.path.abspath(__file__))
heads = collections.Counter(); seen = set(); ex = {}
for f in glob.glob(os.path.join(HERE, "raw", "*.json")):
    for n in json.load(open(f))["data"]["search"]["nodes"]:
        if not n or n["url"] in seen or not n["repository"]["nameWithOwner"].endswith("/TauCeti"):
            continue
        seen.add(n["url"])
        for line in (n["body"] or "").splitlines():
            if re.search(r"\b(AI|LLM|model|agent|tool)\b", line) and re.match(r"\s*(#+|\*\*|- \*\*|[A-Za-z ]{2,30}:)", line):
                k = re.sub(r"\s+", " ", line.strip())[:60]
                heads[k] += 1; ex.setdefault(k, n["url"])
print(len(seen))
for k, v in heads.most_common(15):
    print(v, k, ex[k])
