#!/usr/bin/env python3
"""Sanity checks on cached raw pages: top non-Bot commenters per repo, and mathlib closed-title prefixes."""
import json, glob, os, collections
HERE = os.path.dirname(os.path.abspath(__file__))
c = collections.defaultdict(collections.Counter); titles = collections.Counter()
seen = set()
for f in glob.glob(os.path.join(HERE, "raw", "*.json")):
    for n in json.load(open(f))["data"]["search"]["nodes"]:
        if not n or n["url"] in seen:
            continue
        seen.add(n["url"]); repo = n["repository"]["nameWithOwner"]
        for x in n["comments"]["nodes"] + n["reviews"]["nodes"]:
            a = x["author"]
            if a and a["__typename"] != "Bot":
                c[repo][a["login"]] += 1
        if repo.endswith("mathlib4") and n["state"] == "CLOSED":
            titles[n["title"][:17]] += 1
for repo, cnt in c.items():
    print(repo, cnt.most_common(8))
print(titles.most_common(5))
