#!/usr/bin/env python3
"""Build the field census tables from field/raw-census-2026-11-25/ (offline, deterministic).

  census_build.py sample   -> writes field/raw-census-2026-11-25/sample-<repo>.txt (PR numbers whose comment bodies to fetch)
  census_build.py          -> field/census/prs.jsonl, comments.jsonl, stats.json, field/REPORT-CENSUS.md

Sampling (fixed seed 20261125, documented in REPORT-CENSUS.md):
  * PR level: every PR in the census window (TauCeti, formal-conjectures: all PRs; mathlib4: PRs created
    on/after 2025-06-15, the first `LLM-generated` label).
  * Comment level (bodies): TauCeti and formal-conjectures: random 1000 PRs each; mathlib4: every
    declared PR (label or text evidence) plus random 300 undeclared PRs from the same window.
"""
import glob, hashlib, json, math, os, random, re, statistics, sys
from collections import Counter, defaultdict
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from collect import detect, is_bot  # same evidence-only detector and bot rule as the earlier field sample

RAW = os.path.join(HERE, "raw-census-2026-11-25")
OUT = os.path.join(HERE, "census")
SEED = 20261125
REPOS = {"TauCetiProject/TauCeti": None, "google-deepmind/formal-conjectures": None,
         "leanprover-community/mathlib4": "2025-06-15"}
BODY_N = {"TauCetiProject/TauCeti": 1000, "google-deepmind/formal-conjectures": 1000}
ML_BASELINE = 300
CENSUS_END = "2026-11-25T00:00:00Z"  # PRs created after this are dropped so a re-run of the fetch is comparable

RUBRIC = re.compile(r"<!--tauceti-rubric:([\w-]+)-->")
MARK = re.compile(r"<!--tauceti-")
META_BLOB = re.compile(r"<!--tauceti-meta:v1 (\{.*?\})-->", re.S)
VERDICT = re.compile(r"###\s*(✅|🟡|⛔)\s*([\w-]+)")
MODEL_IN_BODY = re.compile(r"`((?:pi-)?(?:codex|claude)/[\w.-]+|gpt-[\w.-]+)`")
AI_LABEL = re.compile(r"(?i):robot:|🤖|\bAI review\b|AI-generated|AI-assisted|assistance of an AI|\bClaude says\b|"
                      r"on [\w' ]+ behalf|Claude\+Codex|\bclaude-[\w.-]+")


def slug(repo): return repo.replace("/", "__")


def iso(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))


def load_meta(repo):
    since = REPOS[repo]; rows = {}
    for f in sorted(glob.glob(os.path.join(RAW, slug(repo), "meta", "page-*.json"))):
        for pr in json.load(open(f))["data"]["repository"]["pullRequests"]["nodes"]:
            if since and pr["createdAt"] < since: continue
            if pr["createdAt"] >= CENSUS_END: continue
            rows[pr["number"]] = pr
    return rows


def outcome(pr):
    if pr["merged"]: return "merged"
    if pr["state"] == "CLOSED" and pr["title"].startswith("[Merged by Bors]"): return "bors"
    return pr["state"].lower()


def pr_row(repo, pr):
    d = detect(pr)
    o = outcome(pr)
    end = pr["mergedAt"] if o == "merged" else pr["closedAt"] if o in ("bors", "closed") else None
    a = pr["author"]
    return {"repo": repo, "number": pr["number"], "author": a["login"] if a else None, "author_is_bot": bool(is_bot(a)),
            "declared": d["declared"], "author_family": d["family"], "evidence": d["evidence"], "evidence_where": d["where"],
            "outcome": o, "created_at": pr["createdAt"], "closed_at": end, "month": pr["createdAt"][:7],
            "days_to_land": round((iso(end) - iso(pr["createdAt"])).total_seconds() / 86400, 3) if o in ("merged", "bors") else None,
            "n_comments_total": pr["comments"]["totalCount"], "n_reviews_total": pr["reviews"]["totalCount"],
            "llm_label": any(re.search(r"llm", l["name"], re.I) for l in pr["labels"]["nodes"])}


def sample(rows_by_repo):
    os.makedirs(OUT, exist_ok=True)
    for repo, rows in rows_by_repo.items():
        nums = sorted(rows)
        rng = random.Random(f"{SEED}:{repo}")
        if repo in BODY_N:
            pick = sorted(rng.sample(nums, min(BODY_N[repo], len(nums))))
        else:
            dec = [n for n in nums if rows[n]["declared"]]
            und = [n for n in nums if not rows[n]["declared"]]
            pick = sorted(dec + rng.sample(und, min(ML_BASELINE, len(und))))
        open(os.path.join(RAW, f"sample-{slug(repo)}.txt"), "w").write("\n".join(map(str, pick)) + "\n")
        print(repo, len(rows), "PRs;", len(pick), "sampled for bodies")


def run_info(body):
    mb = META_BLOB.search(body); runs = []
    if mb:
        try: runs = json.loads(mb.group(1)).get("runs") or []
        except ValueError: pass
    models = sorted({f"{r.get('provider')}/{r['model']}" for r in runs if r.get("model")})
    if len(models) == 1: return models[0], "meta"
    mm = MODEL_IN_BODY.search(body)
    return (mm.group(1), "heading") if mm else (None, None)


def ctype(who, author, body):
    if is_bot(who): return "bot"
    if who and who["login"] == author: return "author"
    if RUBRIC.search(body): return "ai_rubric"
    if MARK.search(body): return "ai_machine_other"  # reply / meta / scoreboard / review-batch
    if AI_LABEL.search(body): return "ai_selflabelled"
    return "human_unmarked"


def load_bodies(repo):
    out = {}
    for f in sorted(glob.glob(os.path.join(RAW, slug(repo), "bodies", "*.json"))):
        for k, v in json.load(open(f))["data"]["repository"].items():
            if v: out[v["number"]] = v
    return out


def comment_rows(repo, num, author, b):
    rows = []
    def add(kind, who, body, at, extra=None):
        body = body or ""
        if not body.strip(): return
        t = ctype(who, author, body)
        r = {"repo": repo, "pr": num, "kind": kind, "who": who["login"] if who else None, "type": t, "at": at,
             "sha1": hashlib.sha1(body.encode()).hexdigest()[:12], "len": len(body)}
        if t == "ai_rubric":
            m = RUBRIC.search(body); v = VERDICT.search(body); model, src = run_info(body)
            r.update(rubric=m.group(1), verdict={"✅": "pass", "🟡": "request_changes", "⛔": "block"}.get(v.group(1)) if v else None,
                     reviewer_model=model, reviewer_model_src=src)
        rows.append(r)
    for c in b["comments"]["nodes"]: add("issue", c["author"], c["body"], c["createdAt"])
    for rv in b["reviews"]["nodes"]:
        add("review", rv["author"], rv["body"], rv["createdAt"])
        for ic in rv["comments"]["nodes"]: add("inline", rv["author"], ic["body"], rv["createdAt"])
    trunc = b["comments"]["totalCount"] > len(b["comments"]["nodes"]) or b["reviews"]["totalCount"] > len(b["reviews"]["nodes"]) \
        or any(rv["comments"]["totalCount"] > len(rv["comments"]["nodes"]) for rv in b["reviews"]["nodes"])
    return rows, trunc


# ---------- stats ----------
def wilson(k, n, z=1.96):
    if n == 0: return None
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [max(0.0, round((c - h) / d, 4)) + 0.0, min(1.0, round((c + h) / d, 4))]


def boot_median(xs):
    """Distribution-free 95% CI for the median (order statistics, normal approx. to the binomial)."""
    if not xs: return None
    xs = sorted(xs); n = len(xs); h = 1.96 * math.sqrt(n) / 2
    lo, hi = max(0, int(math.floor(n / 2 - h))), min(n - 1, int(math.ceil(n / 2 + h)) - 1)
    return [round(xs[lo], 3), round(xs[hi], 3)]


def prop(k, n): return {"k": k, "n": n, "p": round(k / n, 4) if n else None, "ci": wilson(k, n), "small": n < 10}


def fam(f):  # coarse family for tables; "multiple:..." -> multiple
    return "multiple" if f.startswith("multiple") else f


def main():
    rows_by_repo = {}
    only = sys.argv[2:3] if sys.argv[1:2] == ["sample"] else []
    for repo in (only or REPOS):
        meta = load_meta(repo)
        rows_by_repo[repo] = {n: pr_row(repo, pr) for n, pr in meta.items()}
    if sys.argv[1:2] == ["sample"]:
        sample(rows_by_repo); return
    os.makedirs(OUT, exist_ok=True)
    comments, sampled, truncated = [], {}, Counter()
    for repo, rows in rows_by_repo.items():
        want = [int(x) for x in open(os.path.join(RAW, f"sample-{slug(repo)}.txt")).read().split()]
        bod = load_bodies(repo)
        got = [n for n in want if n in bod]
        sampled[repo] = {"wanted": len(want), "fetched": len(got)}
        for n in got:
            cr, tr = comment_rows(repo, n, rows[n]["author"], bod[n])
            comments += cr; truncated[repo] += tr
            rows[n]["bodies_sampled"] = True; rows[n]["bodies_truncated"] = tr
            rows[n]["n_rubric"] = sum(c["type"] == "ai_rubric" for c in cr)
            rows[n]["n_human_unmarked"] = sum(c["type"] == "human_unmarked" for c in cr)
            rows[n]["reviewer_models"] = sorted({c["reviewer_model"] for c in cr if c.get("reviewer_model")})
    prs = [r for repo in REPOS for _, r in sorted(rows_by_repo[repo].items())]
    with open(os.path.join(OUT, "prs.jsonl"), "w") as f:
        for r in prs: f.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n")
    with open(os.path.join(OUT, "comments.jsonl"), "w") as f:
        for c in sorted(comments, key=lambda c: (c["repo"], c["pr"], c["at"] or "", c["kind"], c["sha1"])):
            f.write(json.dumps(c, sort_keys=True, ensure_ascii=False) + "\n")
    S = analyse(prs, comments, sampled, truncated)
    json.dump(S, open(os.path.join(OUT, "stats.json"), "w"), sort_keys=True, indent=1)
    import census_report
    census_report.write(S, os.path.join(HERE, "REPORT-CENSUS.md"))


def analyse(prs, comments, sampled, truncated):
    S = {"seed": SEED, "census_end": CENSUS_END, "windows": REPOS, "sampled_bodies": sampled, "truncated_prs": dict(truncated)}
    hum = [r for r in prs if not r["author_is_bot"]]
    S["size"] = {repo: {"prs": sum(r["repo"] == repo for r in prs), "prs_nonbot": sum(r["repo"] == repo for r in hum),
                        "comments_sampled": sum(c["repo"] == repo for c in comments),
                        "comments_total_count": sum(r["n_comments_total"] for r in prs if r["repo"] == repo),
                        "reviews_total_count": sum(r["n_reviews_total"] for r in prs if r["repo"] == repo)} for repo in REPOS}
    landed = lambda r: r["outcome"] in ("merged", "bors")
    resolved = lambda r: r["outcome"] != "open"
    # 1. declaration mix + merge rate by family x repo
    mr = {}
    for repo in REPOS:
        R = [r for r in hum if r["repo"] == repo]
        fams = Counter(fam(r["author_family"]) for r in R)
        mr[repo] = {f: dict(prop(sum(landed(r) for r in R if fam(r["author_family"]) == f and resolved(r)),
                                 sum(1 for r in R if fam(r["author_family"]) == f and resolved(r))),
                            prs=c, open=sum(1 for r in R if fam(r["author_family"]) == f and not resolved(r)))
                    for f, c in sorted(fams.items(), key=lambda x: (-x[1], x[0]))}
        mr[repo]["_declared_any"] = prop(sum(landed(r) for r in R if r["declared"] and resolved(r)), sum(1 for r in R if r["declared"] and resolved(r)))
        mr[repo]["_declared_any"]["prs"] = sum(r["declared"] for r in R)
    S["merge_by_family"] = mr
    S["declared_share"] = {repo: prop(sum(r["declared"] for r in hum if r["repo"] == repo), sum(r["repo"] == repo for r in hum)) for repo in REPOS}
    # 2. by month: declared share and merge rate, declared vs undeclared, per repo
    bm = {}
    for repo in REPOS:
        R = [r for r in hum if r["repo"] == repo]
        for m in sorted({r["month"] for r in R}):
            M = [r for r in R if r["month"] == m]
            bm.setdefault(repo, {})[m] = {
                "prs": len(M), "declared_share": prop(sum(r["declared"] for r in M), len(M)),
                "merge_declared": prop(sum(landed(r) for r in M if r["declared"] and resolved(r)), sum(1 for r in M if r["declared"] and resolved(r))),
                "merge_undeclared": prop(sum(landed(r) for r in M if not r["declared"] and resolved(r)), sum(1 for r in M if not r["declared"] and resolved(r))),
                "open": sum(not resolved(r) for r in M)}
    S["by_month"] = bm
    # 3. time to land (days), median + bootstrap CI, by repo x declared
    ttl = {}
    for repo in REPOS:
        for dec in (True, False):
            xs = [r["days_to_land"] for r in hum if r["repo"] == repo and r["declared"] == dec and r["days_to_land"] is not None]
            ttl[f"{repo}|{'declared' if dec else 'undeclared'}"] = {"n": len(xs), "median": round(statistics.median(xs), 3) if xs else None,
                                                                    "ci": boot_median(xs), "small": len(xs) < 10}
    S["time_to_land"] = ttl
    # 4. review mix per repo (sampled PRs): AI vs human share of non-author, non-bot comments
    mix = {}
    for repo in REPOS:
        C = [c for c in comments if c["repo"] == repo]
        t = Counter(c["type"] for c in C)
        rev = t["ai_rubric"] + t["ai_machine_other"] + t["ai_selflabelled"] + t["human_unmarked"]
        mix[repo] = {"types": dict(sorted(t.items())), "ai_share_of_review": prop(rev - t["human_unmarked"], rev),
                     "prs_with_any_human_unmarked": prop(len({c["pr"] for c in C if c["type"] == "human_unmarked"}), sampled[repo]["fetched"]),
                     "prs_with_any_rubric": prop(len({c["pr"] for c in C if c["type"] == "ai_rubric"}), sampled[repo]["fetched"])}
    S["review_mix"] = mix
    # 5. reviewer model x rubric ask rate (current verdict; edited in place)
    rub = [c for c in comments if c["type"] == "ai_rubric"]
    S["rubric_total"] = len(rub)
    S["rubric_model_known"] = sum(1 for c in rub if c.get("reviewer_model"))
    rm = defaultdict(lambda: [0, 0]); rr = defaultdict(lambda: [0, 0]); rmonth = defaultdict(lambda: [0, 0])
    for c in rub:
        ask = c["verdict"] in ("request_changes", "block")
        known = c["verdict"] is not None
        if not known: continue
        for d, k in ((rm, c.get("reviewer_model") or "unknown"), (rr, f"{c.get('reviewer_model') or 'unknown'}|{c['rubric']}"),
                     (rmonth, f"{(c['at'] or '')[:7]}|{c.get('reviewer_model') or 'unknown'}")):
            d[k][0] += ask; d[k][1] += 1
    S["verdict_missing"] = sum(1 for c in rub if c["verdict"] is None)
    S["ask_by_model"] = {k: prop(*v) for k, v in sorted(rm.items())}
    S["ask_by_model_rubric"] = {k: prop(*v) for k, v in sorted(rr.items()) if v[1] >= 1}
    S["ask_by_month_model"] = {k: prop(*v) for k, v in sorted(rmonth.items())}
    # 6. author family x reviewer model (rubric comments on sampled PRs)
    pfam = {(r["repo"], r["number"]): fam(r["author_family"]) for r in prs}
    ax = defaultdict(lambda: [0, 0])
    for c in rub:
        if c["verdict"] is None: continue
        ax[f"{pfam[(c['repo'], c['pr'])]}|{c.get('reviewer_model') or 'unknown'}"][0] += c["verdict"] != "pass"
        ax[f"{pfam[(c['repo'], c['pr'])]}|{c.get('reviewer_model') or 'unknown'}"][1] += 1
    S["ask_by_authorfam_model"] = {k: prop(*v) for k, v in sorted(ax.items())}
    S["rubric_names"] = dict(Counter(c["rubric"] for c in rub).most_common())
    S["authors"] = {repo: {"distinct": len({r["author"] for r in hum if r["repo"] == repo}),
                           "top10_share": prop(sum(c for _, c in Counter(r["author"] for r in hum if r["repo"] == repo).most_common(10)),
                                               sum(1 for r in hum if r["repo"] == repo)),
                           "top5": Counter(r["author"] for r in hum if r["repo"] == repo).most_common(5)} for repo in REPOS}
    # 7. operator check: top authors, and declared-vs-undeclared with the top-3 declared authors removed
    op = {}
    for repo in REPOS:
        R = [r for r in hum if r["repo"] == repo]
        top = [a for a, _ in Counter(r["author"] for r in R).most_common(10)]
        topdec = [a for a, _ in Counter(r["author"] for r in R if r["declared"]).most_common(3)]
        rest = [r for r in R if r["author"] not in topdec]
        op[repo] = {"top_authors": [{"author": a, "prs": sum(r["author"] == a for r in R),
                                     "declared_share": prop(sum(r["declared"] for r in R if r["author"] == a), sum(r["author"] == a for r in R)),
                                     "merge": prop(sum(landed(r) for r in R if r["author"] == a and resolved(r)), sum(1 for r in R if r["author"] == a and resolved(r)))}
                                    for a in top],
                    "top3_declared_authors": topdec,
                    "without_top3_declared": {"declared": prop(sum(landed(r) for r in rest if r["declared"] and resolved(r)), sum(1 for r in rest if r["declared"] and resolved(r))),
                                              "undeclared": prop(sum(landed(r) for r in rest if not r["declared"] and resolved(r)), sum(1 for r in rest if not r["declared"] and resolved(r)))}}
    S["operators"] = op
    S["evidence_where"] = {repo: dict(Counter(r["evidence_where"] for r in hum if r["repo"] == repo and r["declared"]).most_common()) for repo in REPOS}
    return S


if __name__ == "__main__":
    main()
