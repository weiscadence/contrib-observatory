#!/usr/bin/env python3
"""Field collector: AI-declared PRs by other people in the formal-math lane.

Sampling (reproducible; see REPORT-FIELD.md):
  For each repo, run GitHub search queries
    S1 "keyword":   repo:R is:pr <KEYWORDS joined by OR> -author:weiscadence
    S2 "label":     repo:R is:pr label:LLM-generated   (only repos having that label)
    S3 "baseline":  repo:R is:pr -author:weiscadence created:2026-06-01..2026-11-20  (newest 100)
  Per-repo cap CAP_PER_QUERY, global cap 1500 unique PRs. Raw GraphQL pages cached under raw/.
  Re-running with the cache present makes zero API calls.
"""
import json, os, re, subprocess, sys, time, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
os.makedirs(RAW, exist_ok=True)

REPOS = ["TauCetiProject/TauCeti", "leanprover-community/mathlib4", "google-deepmind/formal-conjectures",
         "leanprover/cslib", "ImperialCollegeLondon/FLT", "mpmath/mpmath", "sympy/sympy"]
# GitHub search allows at most 5 boolean operators per query, so keywords go in groups of 3 (2 ORs + the -author NOT)
KEYWORD_GROUPS = ['"Claude" OR "Copilot" OR "Codex"', '"ChatGPT" OR "GPT-5" OR "Gemini"',
                  '"Aristotle" OR "AlphaProof" OR "LLM"', '"Generated with" OR "AI-assisted" OR "AI generated"']
CAP_PER_QUERY = 50
GLOBAL_CAP = 1500
OURS = {"weiscadence"}

Q = """query($q:String!,$after:String){ rateLimit{remaining cost resetAt}
 search(query:$q,type:ISSUE,first:50,after:$after){ issueCount pageInfo{hasNextPage endCursor}
  nodes{ ... on PullRequest{ number title url state merged mergedAt createdAt closedAt body
   author{login __typename} repository{nameWithOwner}
   labels(first:20){nodes{name}}
   commits(first:30){totalCount nodes{commit{message}}}
   comments(first:60){totalCount nodes{author{login __typename}}}
   reviews(first:40){totalCount nodes{author{login __typename} body comments{totalCount}}}
 }}}}"""


def gql(q, after):
    key = hashlib.sha1(f"{q}|{after}".encode()).hexdigest()[:16]
    path = os.path.join(RAW, key + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    args = ["gh", "api", "graphql", "-f", f"query={Q}", "-f", f"q={q}"]
    if after:
        args += ["-f", f"after={after}"]
    for attempt in range(4):
        p = subprocess.run(args, capture_output=True, text=True)
        if p.returncode == 0:
            d = json.loads(p.stdout)
            d["_query"], d["_after"] = q, after
            json.dump(d, open(path, "w"))
            rl = d["data"]["rateLimit"]
            if rl["remaining"] < 200:
                print("rate low, sleeping 600s", rl, file=sys.stderr); time.sleep(600)
            time.sleep(2.5)  # politeness: also stays under the secondary search limit
            return d
        print("gh error", p.stderr[:300], file=sys.stderr)
        time.sleep(30 * (attempt + 1))
    raise SystemExit("giving up on " + q)


def search(q, cap):
    out, after = [], None
    while len(out) < cap:
        d = gql(q, after)
        s = d["data"]["search"]
        out += [n for n in s["nodes"] if n]
        if not s["pageInfo"]["hasNextPage"]:
            break
        after = s["pageInfo"]["endCursor"]
    return out[:cap]


# ---- declaration detection (evidence only; never style) ----
PATTERNS = [
    ("trailer", re.compile(r"^Co-authored-by:\s*(.*(?:Claude|Copilot|Codex|ChatGPT|GPT|Gemini|Cursor|Aider|Devin|Aristotle|openai|anthropic).*)$", re.I | re.M)),
    ("generated", re.compile(r"((?:Generated|Written|Created|Produced|Authored|Drafted|Assisted)\s+(?:with|by|using)\s+\[?(?:Claude|Copilot|Codex|ChatGPT|GPT[\w.\-]*|Gemini|Cursor|Aider|Devin|Aristotle|AlphaProof|o\d|an? (?:LLM|AI))[^\n]{0,60})", re.I)),
    ("mention", re.compile(r"([^\n]{0,60}\b(?:Claude(?: Code| Opus| Sonnet)?(?:[ \-]\d[\w.\-]*)?|GitHub Copilot|Copilot|Codex|ChatGPT|GPT-?[45][\w.\-]*|Gemini(?: [\d.]+)?(?: Pro| Flash| Deep Think)?|Aristotle|AlphaProof|DeepSeek[\w\-]*|Kimina|Goedel-Prover|Cursor|Aider|Devin)\b[^\n]{0,60})")),
]
FAMILIES = [("claude", r"claude|anthropic"), ("copilot", r"copilot"), ("codex/openai", r"codex|chatgpt|gpt-?\d|openai|\bo[134]\b"),
            ("gemini/deepmind", r"gemini|alphaproof|deepmind"), ("aristotle", r"aristotle|harmonic"),
            ("deepseek", r"deepseek"), ("prover-models", r"kimina|goedel"), ("cursor", r"cursor"), ("aider", r"aider"), ("devin", r"devin")]
# a 'mention' only counts as a declaration if it sits near usage language
USAGE = re.compile(r"(used|using|with the help|help of|assist|generated|written|wrote|produced|created|drafted|via|by|ai[- ]?generated|llm)", re.I)


def family(s):
    fams = [f for f, rx in FAMILIES if re.search(rx, s, re.I)]
    return fams[0] if len(fams) == 1 else ("multiple:" + ",".join(fams) if fams else "unspecified-ai")


def detect(pr):
    labels = [l["name"] for l in pr["labels"]["nodes"]]
    commits = "\n".join(c["commit"]["message"] for c in pr["commits"]["nodes"])
    body = pr["body"] or ""
    for kind, rx in PATTERNS[:2]:
        for src, text in (("commit", commits), ("body", body)):
            m = rx.search(text)
            if m:
                ev = m.group(1).strip()
                return {"declared": True, "evidence": ev[:200], "where": f"{src}:{kind}", "family": family(ev)}
    for src, text in (("body", body), ("commit", commits)):
        for m in PATTERNS[2][1].finditer(text):
            ev = m.group(1).strip()
            if USAGE.search(ev):
                return {"declared": True, "evidence": ev[:200], "where": f"{src}:mention", "family": family(ev)}
    llm_labels = [l for l in labels if re.search(r"llm|ai[- ]generated|copilot", l, re.I)]
    if llm_labels:
        return {"declared": True, "evidence": "label:" + llm_labels[0], "where": "label", "family": "unspecified-ai"}
    if pr["author"] and pr["author"]["__typename"] == "Bot" and re.search(r"copilot", pr["author"]["login"], re.I):
        return {"declared": True, "evidence": "author:" + pr["author"]["login"], "where": "author", "family": "copilot"}
    return {"declared": False, "evidence": None, "where": None, "family": "undeclared"}


def is_bot(a):
    return (not a) or a["__typename"] == "Bot" or re.search(r"bot\b|\[bot\]|-bot$|^bors|mathlib-|github-actions|^tauceti-ai-for-science$|^leanprover-radar$", a["login"], re.I)


def record(pr, sample):
    author = pr["author"]["login"] if pr["author"] else None
    bors = pr["state"] == "CLOSED" and pr["title"].startswith("[Merged by Bors]")
    outcome = "merged" if pr["merged"] else "bors" if bors else pr["state"].lower()
    end = pr["mergedAt"] if pr["merged"] else (pr["closedAt"] if bors else None)
    ttm = None
    if end:
        from datetime import datetime
        f = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
        ttm = round((f(end) - f(pr["createdAt"])).total_seconds() / 86400, 2)
    human = 0
    for c in pr["comments"]["nodes"]:
        if not is_bot(c["author"]) and c["author"]["login"] != author:
            human += 1
    for r in pr["reviews"]["nodes"]:
        if not is_bot(r["author"]) and r["author"]["login"] != author:
            human += max(r["comments"]["totalCount"], 1 if (r["body"] or "").strip() else 0)
    d = detect(pr)
    return {"repo": pr["repository"]["nameWithOwner"], "number": pr["number"], "url": pr["url"], "author": author,
            "author_is_bot": bool(pr["author"] and pr["author"]["__typename"] == "Bot"),
            "declared": d["declared"], "model_family": d["family"], "evidence": d["evidence"], "evidence_where": d["where"],
            "outcome": outcome, "created_at": pr["createdAt"], "time_to_merge_days": ttm,
            "human_review_comments": human, "truncated_counts": pr["comments"]["totalCount"] > 60 or pr["reviews"]["totalCount"] > 40,
            "samples": [sample]}


def main():
    recs = {}
    for repo in REPOS:
        qs = [("keyword", f"repo:{repo} is:pr -author:weiscadence {g}") for g in KEYWORD_GROUPS] + [
              ("label", f"repo:{repo} is:pr label:LLM-generated"),
              ("baseline", f"repo:{repo} is:pr -author:weiscadence created:2026-06-01..2026-11-20 sort:created-desc")]
        for name, q in qs:
            cap = 100 if name == "baseline" else CAP_PER_QUERY
            for pr in search(q, cap):
                if not pr.get("number") or (pr["author"] and pr["author"]["login"] in OURS):
                    continue
                k = f"{pr['repository']['nameWithOwner']}#{pr['number']}"
                if k in recs:
                    if name not in recs[k]["samples"]:
                        recs[k]["samples"].append(name)
                    continue
                if len(recs) >= GLOBAL_CAP:
                    continue
                recs[k] = record(pr, name)
            print(repo, name, len(recs), file=sys.stderr)
    with open(os.path.join(HERE, "prs.jsonl"), "w") as f:
        for r in sorted(recs.values(), key=lambda r: (r["repo"], r["number"])):
            f.write(json.dumps(r, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
