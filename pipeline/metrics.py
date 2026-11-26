#!/usr/bin/env python3
"""Step 4: metrics. Writes out/metrics.json in the stamp-numbers.py ledger shape
({generated, counts, evidence, prs}) so REPORT.md numbers are stamped, never typed, plus
out/tables.json for the generated tables. Every metric is defined in SCHEMA.md (§4).
Deterministic: fixed bootstrap seed, sorted iteration, generated = snapshot time.
"""
import collections, re, json, math, os, random, statistics, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAP = os.environ.get("OBS_SNAPSHOT", f"{ROOT}/raw/snapshot")
OUT = os.environ.get("OBS_OUT", f"{ROOT}/out")
METRICS_VERSION = "metrics-v3"  # v3: author-model joins (backfill), Wilson/too-small on every cell; v2: reviewer-model tables
ASK = {"reuse", "api-design", "generality", "docs", "naming", "placement", "scope", "correctness",
       "root-cause", "tests", "ci", "policy", "attribution", "proof-quality", "other"}  # non-actionable excluded


def load(n): return [json.loads(l) for l in open(f"{OUT}/{n}")]


def wilson(k, n, z=1.96):
    if n == 0: return (None, None)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(100 * (c - h)), round(100 * (c + h)))


def boot_mean(xs, reps=2000, seed=0):
    if len(xs) < 2: return (None, None)
    r = random.Random(seed); ms = sorted(statistics.fmean(r.choices(xs, k=len(xs))) for _ in range(reps))
    return (round(ms[int(.025 * reps)], 2), round(ms[int(.975 * reps)], 2))


def pct(k, n): return round(100 * k / n) if n else None


def main():
    led = json.load(open(f"{SNAP}/pr-ledger.json"))
    prs, F, T = load("prs.jsonl"), load("findings.classified.jsonl"), load("threads.jsonl")
    C = load("comments.jsonl")
    counts, ev, tables = {}, {}, {}

    def put(k, items):  # items: list of PR dicts (evidence = their URLs) or an int
        if isinstance(items, int): counts[k] = items; ev[k] = []
        else: counts[k] = len(items); ev[k] = [p["url"] for p in items]

    landed = [p for p in prs if p["bucket"] == "landed"]; closed = [p for p in prs if p["bucket"] == "closed_unmerged"]
    put("prs_total", prs); put("prs_landed", landed); put("prs_closed", closed)
    put("prs_open", [p for p in prs if p["bucket"] == "open"])
    put("landed_merge", [p for p in landed if p["via"] == "merged"]); put("landed_bors", [p for p in landed if p["via"] == "bors"])
    put("landed_human_merger", [p for p in landed if p["merger"] and not p["merger_is_bot"]])
    put("landed_bot_merger", [p for p in landed if p["merger_is_bot"]])
    lo, hi = wilson(len(landed), len(landed) + len(closed)); counts["merge_rate_lo"], counts["merge_rate_hi"] = lo, hi; ev["merge_rate_lo"] = ev["merge_rate_hi"] = []

    # merge rate by repo and by reviewer type
    def rate_table(key):
        g = collections.defaultdict(list)
        for p in prs: g[p[key]].append(p)
        rows = []
        for k in sorted(g):
            ps = g[k]; L = sum(p["bucket"] == "landed" for p in ps); X = sum(p["bucket"] == "closed_unmerged" for p in ps)
            O = sum(p["bucket"] == "open" for p in ps); lo, hi = wilson(L, L + X)
            rows.append(dict(group=k, n=len(ps), landed=L, closed=X, open=O, rate=pct(L, L + X), ci=[lo, hi]))
        return rows
    tables["by_repo"] = rate_table("repo"); tables["by_reviewer_type"] = rate_table("reviewer_type")
    for r in tables["by_reviewer_type"]:
        k = r["group"].replace("-", "_")
        put(f"rt_{k}_n", r["n"]); put(f"rt_{k}_landed", r["landed"]); put(f"rt_{k}_closed", r["closed"])

    # comments by reviewer type
    ct = collections.Counter(c["reviewer_type"] for c in C)
    for k in sorted(ct): put(f"comments_{k}", ct[k])
    put("comments_total", len(C))

    # findings, friction (open asks)
    asks = [f for f in F if f["class"] in ASK]
    put("findings_total", len(F)); put("findings_asks", len(asks))
    fr = collections.Counter(f"{f['repo']}#{f['pr']}" for f in asks)
    for p in prs: p["friction_open_asks"] = fr.get(p["key"], 0)
    put("prs_zero_friction_landed", [p for p in landed if p["friction_open_asks"] == 0])
    reviewed = [p for p in prs if p["reviewer_type"] != "none"]
    put("prs_reviewed", reviewed)
    fx = [p["friction_open_asks"] for p in reviewed]
    counts["friction_mean_x100"] = round(100 * statistics.fmean(fx)) if fx else 0; ev["friction_mean_x100"] = []
    put("friction_median", int(statistics.median(fx)) if fx else 0)

    # failure classes (top) : by findings and by distinct PRs
    cls = collections.Counter(f["class"] for f in asks)
    cls_prs = {c: sorted({f"{f['repo']}#{f['pr']}" for f in asks if f["class"] == c}) for c in cls}
    tables["classes"] = [dict(cls=c, findings=n, prs=len(cls_prs[c]),
                              human=sum(1 for f in asks if f["class"] == c and f["reviewer_type"] == "human"),
                              ai_rubric=sum(1 for f in asks if f["class"] == c and f["reviewer_type"] == "ai_rubric"),
                              ai_assisted=sum(1 for f in asks if f["class"] == c and f["reviewer_type"] == "ai_assisted"))
                         for c, n in sorted(cls.items(), key=lambda kv: (-kv[1], kv[0]))]
    for i, r in enumerate(tables["classes"][:3], 1):
        counts[f"top{i}_findings"] = r["findings"]; ev[f"top{i}_findings"] = []
    counts["n_classes_used"] = len(cls); ev["n_classes_used"] = []

    # threads: resolution and recurrence (ai_rubric only)
    st = collections.Counter(t["status"] for t in T)
    put("threads_total", len(T)); [put(f"threads_{k}", st[k]) for k in ("resolved", "never_resolved", "open")]
    put("threads_recurred_loose", sum(t["recurred_loose"] for t in T)); put("threads_recurred_strict", sum(t["recurred_strict"] for t in T))
    put("threads_blocked", sum(t["blocked"] for t in T))
    pmap = {p["key"]: p for p in prs}
    bl = sorted({f"{t['repo']}#{t['pr']}" for t in T if t["blocked"]})
    put("prs_blocked", [pmap[k] for k in bl]); put("prs_blocked_closed", [pmap[k] for k in bl if pmap[k]["bucket"] == "closed_unmerged"])
    lo, hi = wilson(counts["threads_recurred_loose"], len(T)); counts["recur_loose_lo"], counts["recur_loose_hi"] = lo, hi
    ev["recur_loose_lo"] = ev["recur_loose_hi"] = []

    # human-finding resolution (SCHEMA §3.6): only inline asks whose harvest row carries a review thread
    # are measurable; everything else (review bodies, conversation comments, old snapshots) is unknown
    rh = []
    for t in ("human", "ai_assisted", "bot"):
        a = [f for f in asks if f["reviewer_type"] == t]
        known = [f for f in a if f.get("thread_id") and f.get("thread_resolved") is not None]
        rh.append(dict(type=t, asks=len(a), threads=len({f["thread_id"] for f in known}),
                       resolved=sum(f["thread_resolved"] is True for f in known),
                       unresolved=sum(f["thread_resolved"] is False for f in known), unknown=len(a) - len(known)))
    tables["resolution_human"] = rh
    put("hasks_total", sum(r["asks"] for r in rh)); put("hasks_resolved", sum(r["resolved"] for r in rh))
    put("hasks_unresolved", sum(r["unresolved"] for r in rh)); put("hasks_unknown", sum(r["unknown"] for r in rh))
    put("hasks_threads", sum(r["threads"] for r in rh))

    # time to first review (hours), rounds
    def hrs(a, b): return (dt.datetime.fromisoformat(b.replace("Z", "+00:00")) - dt.datetime.fromisoformat(a.replace("Z", "+00:00"))).total_seconds() / 3600
    ttfr = sorted(hrs(p["created_at"], p["first_review_at"]) for p in prs if p["created_at"] and p["first_review_at"])
    tth = sorted(hrs(p["created_at"], p["first_human_review_at"]) for p in prs if p["created_at"] and p["first_human_review_at"])
    put("ttfr_human_n", len(tth)); counts["ttfr_human_median_h"] = round(statistics.median(tth)) if tth else 0; ev["ttfr_human_median_h"] = []
    put("ttfr_n", len(ttfr)); counts["ttfr_median_h"] = round(statistics.median(ttfr)) if ttfr else 0; ev["ttfr_median_h"] = []
    rr = [p["rubric_rounds"] for p in prs if p["rubric_rounds"]]
    put("rubric_round_prs", len(rr)); counts["rubric_rounds_median"] = int(statistics.median(rr)) if rr else 0
    counts["rubric_rounds_max"] = max(rr) if rr else 0; ev["rubric_rounds_median"] = ev["rubric_rounds_max"] = []

    # trend by month opened
    tr = []
    for m in sorted({p["month"] for p in prs}):
        ps = [p for p in prs if p["month"] == m]; L = sum(p["bucket"] == "landed" for p in ps); X = sum(p["bucket"] == "closed_unmerged" for p in ps)
        rv = [p["friction_open_asks"] for p in ps if p["reviewer_type"] != "none"]
        tc = [p["friction_open_asks"] for p in ps if p["repo"] == "TauCetiProject/TauCeti"]
        tr.append(dict(month=m, n=len(ps), landed=L, closed=X, open=len(ps) - L - X, rate=pct(L, L + X), rate_ci=list(wilson(L, L + X)),
                       reviewed=len(rv), friction_mean=round(statistics.fmean(rv), 2) if rv else None, friction_ci=list(boot_mean(rv)),
                       tauceti_n=len(tc), tauceti_friction_mean=round(statistics.fmean(tc), 2) if tc else None, tauceti_ci=list(boot_mean(tc))))
    tables["trend"] = tr; counts["trend_months"] = len(tr); ev["trend_months"] = []

    # verified subset: Lean repo, landed, and a human sign-off (human merger or human APPROVED review)
    ver = [p for p in landed if p["lean"] and ((p["merger"] and not p["merger_is_bot"]) or p["human_approved"])]
    put("lean_prs", [p for p in prs if p["lean"]]); put("lean_landed", [p for p in landed if p["lean"]])
    put("verified", ver)
    put("lean_landed_bot_only", [p for p in landed if p["lean"] and p not in ver])
    # per-repo CI rule (raw/ci-evidence.json, hand-collected via gh api): strict = the PR's type-check run
    # succeeded AND the repo's CI rejects sorry; the rest of `verified` is type-checked only
    ci = json.load(open(f"{ROOT}/raw/ci-evidence.json"))
    def strict(p):
        e = ci["prs"].get(p["key"]); r = ci["repos"].get(p["repo"], {})
        return bool(e and e["conclusion"] == "success" and r.get("typecheck") and r.get("sorry_blocked"))
    put("verified_strict", [p for p in ver if strict(p)]); put("verified_typecheck_only", [p for p in ver if not strict(p)])
    put("verified_ci_evidence", [p for p in ver if p["key"] in ci["prs"]])
    tables["ci_rules"] = [dict(repo=k, typecheck=v["typecheck"], sorry_blocked=v["sorry_blocked"], workflow=v["workflow"],
                               lean_landed=sum(1 for p in landed if p["repo"] == k)) for k, v in sorted(ci["repos"].items())]
    tables["verified_evidence"] = [dict(key=p["key"], strict=strict(p), run=ci["prs"].get(p["key"], {}).get("typecheck_run", "none"),
                                        sorry_added=ci["prs"].get(p["key"], {}).get("sorry_added_in_diff"),
                                        sorry_blocked=ci["repos"].get(p["repo"], {}).get("sorry_blocked")) for p in ver]

    # author model provenance (extract-v4: PR body, else backfill "proven"; "likely" kept apart)
    am = collections.Counter(p["author_model"] for p in prs)
    tables["author_model"] = [dict(model=k, family=next(p["author_family"] for p in prs if p["author_model"] == k), n=v,
                                   from_body=sum(1 for p in prs if p["author_model"] == k and p["author_model_source"] == "pr_body"),
                                   from_backfill=sum(1 for p in prs if p["author_model"] == k and p["author_model_source"] == "backfill_proven"))
                              for k, v in sorted(am.items(), key=lambda kv: (kv[0] == "unknown", -kv[1], kv[0]))]
    lk = collections.Counter(p["author_model_likely"] for p in prs if p["author_model_likely"])
    tables["author_likely"] = [dict(model=k, n=v) for k, v in sorted(lk.items(), key=lambda kv: (-kv[1], kv[0]))]
    put("author_model_known", [p for p in prs if p["author_model"] != "unknown"])
    put("author_from_body", [p for p in prs if p["author_model_source"] == "pr_body"])
    put("author_from_backfill", [p for p in prs if p["author_model_source"] == "backfill_proven"])
    put("author_likely_n", [p for p in prs if p["author_model_likely"]])
    put("author_unknown_n", [p for p in prs if p["author_model"] == "unknown" and not p["author_model_likely"]])
    put("author_conflicts", [p for p in prs if p["author_model_backfill_conflict"]])
    put("author_exact_ids", len({p["author_model"] for p in prs if p["author_model"] != "unknown" and p["author_family"] != "mixed"}))
    put("author_families", len({p["author_family"] for p in prs if p["author_family"] not in ("unknown", "mixed")}))
    put("author_mixed_n", [p for p in prs if p["author_family"] == "mixed"])

    # classifier agreement with gold
    gold = [json.loads(l) for l in open(f"{ROOT}/gold/gold-40.jsonl")]
    byid = {f["id"]: f for f in F}
    pairs = [(g["label"], byid[g["id"]]["class"]) for g in gold if g["id"] in byid]
    labels = sorted({a for a, _ in pairs} | {b for _, b in pairs})
    ga = []
    for l in labels:
        tp = sum(a == l and b == l for a, b in pairs); fp = sum(a != l and b == l for a, b in pairs); fn = sum(a == l and b != l for a, b in pairs)
        ga.append(dict(cls=l, support=tp + fn, predicted=tp + fp, tp=tp, precision=pct(tp, tp + fp), recall=pct(tp, tp + fn)))
    tables["gold"] = ga
    tables["gold_confusion"] = sorted(collections.Counter(f"{a} -> {b}" for a, b in pairs if a != b).items(), key=lambda kv: (-kv[1], kv[0]))
    put("gold_n", len(pairs)); put("gold_agree", sum(a == b for a, b in pairs)); put("gold_missing", len(gold) - len(pairs))
    lo, hi = wilson(counts["gold_agree"], len(pairs)); counts["gold_lo"], counts["gold_hi"] = lo, hi; ev["gold_lo"] = ev["gold_hi"] = []
    # rubric-tag agreement (secondary reference, dev set the rules were tuned on)
    gid = {g["id"] for g in gold}
    rb = [f for f in F if f["rubric_class"]]
    put("rubric_ref_n", len(rb)); put("rubric_ref_agree", sum(f["class"] == f["rubric_class"] for f in rb))
    put("rubric_ref_dev_n", sum(1 for f in rb if f["id"] not in gid))
    put("rubric_ref_dev_agree", sum(1 for f in rb if f["id"] not in gid and f["class"] == f["rubric_class"]))


    # reviewer model (SCHEMA §2b): unit = ai_rubric comment; model from the tauceti-meta runs blob.
    # The comment's current state is what we see: a ✅ ("approve") is a comment edited after the fix,
    # so approve share = share of a model's comments now standing at pass, not a first-pass approval rate.
    RB = [c for c in C if c["reviewer_type"] == "ai_rubric"]
    put("rubric_comments", len(RB)); put("rubric_model_known", sum(1 for c in RB if c["reviewer_model"]))
    agent_logins = {"tauceti-ai-for-science", "mccorvie-agent", "frederic-mahe-bot"}
    hum_login = [c for c in RB if c["who"] not in agent_logins and not c["who"].endswith("[bot]")]
    put("rubric_under_human_login", len(hum_login)); put("rubric_human_login_accounts", len({c["who"] for c in hum_login}))
    put("rubric_under_agent_login", len(RB) - len(hum_login))
    tables["rubric_by_login"] = [dict(who=w, rubric=sum(1 for c in RB if c["who"] == w),
                                      other=sum(1 for c in C if c["who"] == w and c["reviewer_type"] not in ("ai_rubric",)),
                                      human_typed=sum(1 for c in C if c["who"] == w and c["reviewer_type"] in ("human", "ai_assisted")))
                                 for w in sorted({c["who"] for c in RB}, key=lambda w: (-sum(1 for c in RB if c["who"] == w), w))]
    VK = lambda c: "request_changes" if c["verdict"] in ("request", "block") else "approve"
    models = sorted({c["reviewer_model"] for c in RB if c["reviewer_model"]})
    rm = []
    for m in sorted(models, key=lambda m: (-sum(c["reviewer_model"] == m for c in RB), m)):
        cs = [c for c in RB if c["reviewer_model"] == m]; rc = sum(VK(c) == "request_changes" for c in cs)
        lo, hi = wilson(len(cs) - rc, len(cs))
        rm.append(dict(model=m, n=len(cs), prs=len({(c["repo"], c["pr"]) for c in cs}), rubrics=len({c["rubric"] for c in cs}),
                       request=rc, block=sum(c["verdict"] == "block" for c in cs), approve=len(cs) - rc,
                       approve_pct=pct(len(cs) - rc, len(cs)), approve_ci=[lo, hi],
                       first_at=min(c["at"] for c in cs)[:10], last_at=max(c["at"] for c in cs)[:10]))
    tables["reviewer_models"] = rm
    put("reviewer_models_n", len(models)); put("reviewer_prs", len({(c["repo"], c["pr"]) for c in RB}))
    fam = collections.Counter(m.split("/")[0].replace("pi-", "") for m in (c["reviewer_model"] for c in RB if c["reviewer_model"]))
    for k in sorted(fam): put(f"reviewer_family_{k}", fam[k])
    rubrics = sorted({c["rubric"] for c in RB})
    tables["model_rubric"] = dict(models=[r["model"] for r in rm], rows=[
        dict(rubric=rb, cells=[[sum(1 for c in RB if c["reviewer_model"] == m and c["rubric"] == rb and VK(c) == "request_changes"),
                                sum(1 for c in RB if c["reviewer_model"] == m and c["rubric"] == rb)] for m in [r["model"] for r in rm]])
        for rb in sorted(rubrics, key=lambda rb: (-sum(c["rubric"] == rb for c in RB), rb))])
    # ---- author model joins (SCHEMA §3.4b). Cell n = observations in the cell; n < SMALL => "too small", no conclusions.
    SMALL = 5
    put("small_threshold", SMALL)
    def gk(p, level):  # author group: known model/family; likely kept as its own prefixed group; else unknown
        if p["author_model"] != "unknown": return p["author_model"] if level == "exact" else p["author_family"]
        if p["author_model_likely"]: return "likely:" + (p["author_model_likely"] if level == "exact" else p["author_family_likely"])
        return "unknown"
    gorder = lambda g: (g == "unknown", g.startswith("likely:"), g)
    pm = {p["key"]: p for p in prs}
    rfam = lambda m: m.split("/")[0].replace("pi-", "")
    asks_by_pr = collections.defaultdict(list)
    for f in asks: asks_by_pr[f"{f['repo']}#{f['pr']}"].append(f)

    def outcome_rows(level, subset=lambda p: True):
        g = collections.defaultdict(list)
        for p in prs:
            if subset(p): g[gk(p, level)].append(p)
        rows = []
        for k in sorted(g, key=gorder):
            ps = g[k]; L = sum(p["bucket"] == "landed" for p in ps); X = sum(p["bucket"] == "closed_unmerged" for p in ps)
            rv = [p["friction_open_asks"] for p in ps if p["reviewer_type"] != "none"]
            z = sum(1 for x in rv if x == 0)
            rows.append(dict(group=k, n=len(ps), landed=L, closed=X, open=len(ps) - L - X, resolved=L + X, rate=pct(L, L + X),
                             ci=list(wilson(L, L + X)), small_rate=(L + X) < SMALL, reviewed=len(rv),
                             friction_mean=round(statistics.fmean(rv), 2) if rv else None, friction_ci=list(boot_mean(rv)),
                             zero=z, zero_pct=pct(z, len(rv)), zero_ci=list(wilson(z, len(rv))), small_fr=len(rv) < SMALL))
        return rows
    tables["author_family_outcomes"] = outcome_rows("family")
    tables["author_exact_outcomes"] = outcome_rows("exact")
    put("author_groups_small_rate", sum(r["small_rate"] for r in tables["author_family_outcomes"]))

    # finding classes by author family (cell = asks of that class / all asks on PRs of that author group)
    fam_groups = [r["group"] for r in tables["author_family_outcomes"]]
    cls_order = [r["cls"] for r in tables["classes"]]
    tot = {g: sum(len(asks_by_pr[p["key"]]) for p in prs if gk(p, "family") == g) for g in fam_groups}
    cells = []
    for c in cls_order:
        row = []
        for g in fam_groups:
            k = sum(1 for p in prs if gk(p, "family") == g for f in asks_by_pr[p["key"]] if f["class"] == c)
            row.append(dict(k=k, n=tot[g], pct=pct(k, tot[g]), ci=list(wilson(k, tot[g])), small=k < SMALL))
        cells.append(dict(cls=c, cells=row))
    tables["author_classes"] = dict(groups=fam_groups, totals=[tot[g] for g in fam_groups], rows=cells)

    # author x reviewer grids. unit = rubric comment (flagged = request/block); PR column = distinct PRs in the cell
    def grid_rows(alevel, rlevel):
        g = collections.defaultdict(lambda: [0, 0, set()])
        for c in RB:
            if not c["reviewer_model"]: continue
            k = f"{c['repo']}#{c['pr']}"; a = gk(pm[k], alevel); r = c["reviewer_model"] if rlevel == "exact" else rfam(c["reviewer_model"])
            x = g[(a, r)]; x[0] += 1; x[1] += VK(c) == "request_changes"; x[2].add(k)
        arev = collections.defaultdict(set)
        for c in RB:
            if c["reviewer_model"]: arev[gk(pm[f"{c['repo']}#{c['pr']}"], alevel)].add(f"{c['repo']}#{c['pr']}")
        rows = []
        for (a, r), x in sorted(g.items(), key=lambda kv: (gorder(kv[0][0]), kv[0][1])):
            rows.append(dict(author=a, reviewer=r, comments=x[0], flagged=x[1], flagged_pct=pct(x[1], x[0]), flagged_ci=list(wilson(x[1], x[0])),
                             prs=len(x[2]), author_prs=len(arev[a]), prs_pct=pct(len(x[2]), len(arev[a])),
                             prs_ci=list(wilson(len(x[2]), len(arev[a]))), small_c=x[0] < SMALL, small_p=len(x[2]) < SMALL))
        return rows
    tables["author_x_reviewer"] = grid_rows("exact", "exact")
    tables["author_x_reviewer_family"] = grid_rows("family", "family")
    put("grid_cells", len(tables["author_x_reviewer"])); put("grid_family_cells", len(tables["author_x_reviewer_family"]))
    put("grid_comments", sum(r["comments"] for r in tables["author_x_reviewer"]))
    put("grid_comments_author_known", sum(r["comments"] for r in tables["author_x_reviewer"] if r["author"] != "unknown" and not r["author"].startswith("likely:")))
    put("grid_cells_small", sum(r["small_c"] for r in tables["author_x_reviewer"]))
    put("grid_family_cells_small", sum(r["small_c"] for r in tables["author_x_reviewer_family"]))
    put("grid_author_known_prs", [p for p in prs if p["author_model"] != "unknown" and p["reviewer_models"]])
    put("rubric_prs_author_unknown", [p for p in prs if p["author_model"] == "unknown" and p["reviewer_models"]])

    # by month: PR outcomes / friction by month opened x author family; rubric comments by comment month x author family x reviewer vendor
    mo = []
    for m in sorted({p["month"] for p in prs}):
        for r in outcome_rows("family", lambda p, m=m: p["month"] == m): mo.append(dict(month=m, **r))
    tables["author_month"] = mo
    gm = collections.defaultdict(lambda: [0, 0])
    for c in RB:
        if not c["reviewer_model"]: continue
        a = gk(pm[f"{c['repo']}#{c['pr']}"], "family"); x = gm[(c["at"][:7], a, rfam(c["reviewer_model"]))]; x[0] += 1; x[1] += VK(c) == "request_changes"
    tables["author_x_reviewer_month"] = [dict(month=m, author=a, reviewer=r, comments=x[0], flagged=x[1], flagged_pct=pct(x[1], x[0]),
                                              flagged_ci=list(wilson(x[1], x[0])), small=x[0] < SMALL)
                                         for (m, a, r), x in sorted(gm.items(), key=lambda kv: (kv[0][0], gorder(kv[0][1]), kv[0][2]))]
    put("month_cells_small", sum(r["small_rate"] for r in mo)); put("month_cells", len(mo))

    tables["prs"] = [dict(key=p["key"], url=p["url"], bucket=p["bucket"], via=p["via"], reviewer_type=p["reviewer_type"],
                          friction=p["friction_open_asks"], month=p["month"], lean=p["lean"], author_model=p["author_model"]) for p in prs]
    meta = dict(generated=led["generated"], counts=dict(sorted(counts.items())), evidence=dict(sorted(ev.items())),
                prs=led["prs"], versions=dict(metrics=METRICS_VERSION))
    json.dump(meta, open(f"{OUT}/metrics.json", "w"), indent=1, sort_keys=True, ensure_ascii=False)
    json.dump(tables, open(f"{OUT}/tables.json", "w"), indent=1, sort_keys=True, ensure_ascii=False)
    print(f"[{METRICS_VERSION}] {len(counts)} counts; gold {counts['gold_agree']}/{counts['gold_n']}")


if __name__ == "__main__":
    main()
