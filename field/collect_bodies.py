#!/usr/bin/env python3
"""Fetch comment BODIES for the TauCeti PRs in prs.jsonl (read-only GraphQL, cached).

Why: the original field/raw pages carry commenter logins only, so reviewer type could only be
guessed from the login. TauCeti rubric comments are identified by a body marker
(`<!--tauceti-rubric:...-->`), so we need the bodies. Output is a NEW dated raw dir,
raw-bodies-2026-11-25/, sealed by SHA256SUMS; the original field/raw/ is untouched.
Re-running with the cache present makes zero API calls.  Usage: collect_bodies.py [--fetch]
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, "raw-bodies-2026-11-25")
BATCH = 5
FIELDS = """number comments(first:100){totalCount nodes{author{login __typename} body}}
 reviews(first:100){totalCount nodes{author{login __typename} body comments(first:100){totalCount nodes{body}}}}"""


def pr_numbers():
    rows = [json.loads(l) for l in open(os.path.join(HERE, "prs.jsonl"))]
    return sorted(r["number"] for r in rows if r["repo"] == "TauCetiProject/TauCeti")


def long_review_prs():
    out = []
    for f in sorted(os.listdir(DIR)):
        if f.startswith("reviews-") or not f.endswith(".json"): continue
        for k, v in json.load(open(os.path.join(DIR, f)))["data"]["repository"].items():
            if v and v["reviews"]["totalCount"] > 100: out.append(int(k[1:]))
    return sorted(out)


def fetch_all_reviews(n):
    """PRs with >100 reviews: page through every review (cursor), keep all nodes."""
    path = os.path.join(DIR, f"reviews-{n}.json")
    if os.path.exists(path): return
    if "--fetch" not in sys.argv: raise SystemExit(f"missing {path}; run with --fetch")
    nodes, after = [], None
    while True:
        a = f', after:"{after}"' if after else ""
        q = ("query{repository(owner:\"TauCetiProject\",name:\"TauCeti\"){pullRequest(number:%d){reviews(first:100%s){totalCount "
             "pageInfo{hasNextPage endCursor} nodes{author{login __typename} body comments(first:100){totalCount nodes{body}}}}}}}" % (n, a))
        p = subprocess.run(["gh", "api", "graphql", "-f", f"query={q}"], capture_output=True, text=True)
        if p.returncode: raise SystemExit("gh error: " + p.stderr[:300])
        r = json.loads(p.stdout)["data"]["repository"]["pullRequest"]["reviews"]
        nodes += r["nodes"]
        if not r["pageInfo"]["hasNextPage"]: break
        after = r["pageInfo"]["endCursor"]; time.sleep(1.5)
    json.dump({"number": n, "totalCount": r["totalCount"], "nodes": nodes}, open(path, "w"), sort_keys=True)


def main():
    os.makedirs(DIR, exist_ok=True)
    nums = pr_numbers()
    for i in range(0, len(nums), BATCH):
        chunk = nums[i:i + BATCH]
        path = os.path.join(DIR, f"{chunk[0]}-{chunk[-1]}.json")
        if os.path.exists(path):
            continue
        if "--fetch" not in sys.argv:
            raise SystemExit(f"missing {path}; run with --fetch (network, read-only)")
        q = "query{repository(owner:\"TauCetiProject\",name:\"TauCeti\"){" + " ".join(
            f"p{n}:pullRequest(number:{n}){{{FIELDS}}}" for n in chunk) + "}}"
        p = subprocess.run(["gh", "api", "graphql", "-f", f"query={q}"], capture_output=True, text=True)
        if p.returncode:
            raise SystemExit("gh error: " + p.stderr[:300])
        json.dump(json.loads(p.stdout), open(path, "w"), sort_keys=True)
        time.sleep(1.5)
    for n in long_review_prs(): fetch_all_reviews(n)
    print(f"{len(nums)} PRs, {len(os.listdir(DIR))} files")


if __name__ == "__main__":
    main()
