#!/usr/bin/env python3
"""Field census (read-only GraphQL, cached, resumable).

Phase "meta": every PR of a repo via repository.pullRequests (CREATED_AT asc), 100 per page, with body,
  labels, first 5 commit messages, comment/review totals. One cached file per page, keyed by page index;
  each file stores the cursor it was fetched with, so the chain is reproducible.
Phase "bodies": comment + review bodies for a fixed-seed sample of PRs (see SAMPLE in census_build.py),
  5 PRs per aliased query.
Usage: census.py meta OWNER/NAME [--since YYYY-MM-DD]   |   census.py bodies OWNER/NAME NUMS_FILE
Raw dir: field/raw-census-2026-11-25/<owner>__<name>/{meta,bodies}/
Rate limits: reads rateLimit each call; sleeps to reset when remaining < 300; on HTTP 403/429 honours
Retry-After (default 60 s) with backoff.
"""
import json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw-census-2026-11-25")

META_Q = """query($o:String!,$n:String!,$after:String){ rateLimit{remaining cost resetAt}
 repository(owner:$o,name:$n){ pullRequests(first:%d,after:$after,orderBy:{field:CREATED_AT,direction:%s}){
  totalCount pageInfo{hasNextPage endCursor}
  nodes{ number title state merged mergedAt createdAt closedAt body author{login __typename}
   labels(first:10){nodes{name}} commits(first:5){totalCount nodes{commit{message}}}
   comments{totalCount} reviews{totalCount} }}}}"""

BODY_FIELDS = """number comments(first:100){totalCount nodes{author{login __typename} body createdAt}}
 reviews(first:60){totalCount nodes{author{login __typename} body state createdAt comments(first:60){totalCount nodes{body}}}}"""


def gh(args):
    for attempt in range(8):
        p = subprocess.run(["gh", "api", "graphql", "-i"] + args, capture_output=True, text=True)
        head, _, body = p.stdout.partition("\r\n\r\n")
        if not body: head, _, body = p.stdout.partition("\n\n")
        status = re.search(r"HTTP/\S+ (\d+)", head)
        code = int(status.group(1)) if status else 0
        if p.returncode == 0 and code == 200:
            d = json.loads(body)
            if d.get("errors") and not d.get("data"):
                print("gql errors", str(d["errors"])[:300], file=sys.stderr); time.sleep(20 * (attempt + 1)); continue
            rl = (d.get("data") or {}).get("rateLimit")
            if rl and rl["remaining"] < 300:
                import datetime
                reset = datetime.datetime.fromisoformat(rl["resetAt"].replace("Z", "+00:00")).timestamp()
                w = max(30, reset - time.time() + 10); print(f"rate low {rl}, sleep {w:.0f}s", file=sys.stderr); time.sleep(w)
            return d
        ra = re.search(r"(?im)^retry-after:\s*(\d+)", head)
        wait = int(ra.group(1)) if ra else (60 if code in (403, 429) else 15) * (attempt + 1)
        print(f"http {code} rc {p.returncode}; sleep {wait}s; {p.stderr[:200]}", file=sys.stderr)
        time.sleep(wait)
    raise SystemExit("giving up")


def meta(repo, page_size=100, since=None):
    o, n = repo.split("/")
    d_out = os.path.join(RAW, f"{o}__{n}", "meta"); os.makedirs(d_out, exist_ok=True)
    i, after = 0, None
    while True:
        path = os.path.join(d_out, f"page-{i:05d}.json")
        if os.path.exists(path):
            d = json.load(open(path))
        else:
            args = ["-f", "query=" + META_Q % (page_size, "DESC" if since else "ASC"), "-f", f"o={o}", "-f", f"n={n}"]
            if after: args += ["-f", f"after={after}"]
            d = gh(args); d["_after"] = after
            json.dump(d, open(path, "w"), sort_keys=True)
            time.sleep(0.5)
        prs = d["data"]["repository"]["pullRequests"]
        if i % 20 == 0: print(repo, i, prs["totalCount"], d["data"].get("rateLimit"), file=sys.stderr)
        if not prs["pageInfo"]["hasNextPage"]: break
        if since and prs["nodes"] and prs["nodes"][-1]["createdAt"] < since: break  # DESC: past the window
        after = prs["pageInfo"]["endCursor"]; i += 1
    print(repo, "meta done", i + 1, "pages", file=sys.stderr)


def bodies(repo, nums_file):
    o, n = repo.split("/")
    d_out = os.path.join(RAW, f"{o}__{n}", "bodies"); os.makedirs(d_out, exist_ok=True)
    nums = sorted(int(x) for x in open(nums_file).read().split())
    for i in range(0, len(nums), 5):
        chunk = nums[i:i + 5]
        path = os.path.join(d_out, f"{chunk[0]:06d}-{chunk[-1]:06d}.json")
        if os.path.exists(path): continue
        q = "query{rateLimit{remaining cost resetAt} repository(owner:\"%s\",name:\"%s\"){" % (o, n) + " ".join(
            f"p{x}:pullRequest(number:{x}){{{BODY_FIELDS}}}" for x in chunk) + "}}"
        d = gh(["-f", f"query={q}"])
        json.dump(d, open(path, "w"), sort_keys=True)
        if i % 100 == 0: print(repo, "bodies", i, len(nums), d["data"].get("rateLimit"), file=sys.stderr)
        time.sleep(0.5)
    print(repo, "bodies done", len(nums), file=sys.stderr)


if __name__ == "__main__":
    if sys.argv[1] == "meta": meta(sys.argv[2], 100, sys.argv[4] if len(sys.argv) > 4 and sys.argv[3] == "--since" else None)
    else: bodies(sys.argv[2], sys.argv[3])
