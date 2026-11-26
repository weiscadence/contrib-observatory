#!/usr/bin/env python3
"""field/prs.jsonl -> field/stats.json + field/REPORT-FIELD.md. No network."""
import json, os, math, statistics
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
rows = [json.loads(l) for l in open(os.path.join(HERE, "prs.jsonl"))]
humans = [r for r in rows if not r["author_is_bot"]]

# ---- reviewer type by comment MARKER, not login (TauCeti only; needs raw-bodies-2026-11-25/) ----
import sys; sys.path.insert(0, HERE)
from tauceti_types import load as load_bodies, count as count_types
_bodies = load_bodies()
FIX = {"login_published": 0, "login_full": 0, "marker": 0, "machine": 0, "rubric": 0, "ai_labelled": 0, "prs": 0}
BY_LOGIN = defaultdict(lambda: [0, 0, 0])
for r in rows:
    r["human_review_comments_published"] = r["human_review_comments"]
    if r["repo"] != "TauCetiProject/TauCeti":
        continue
    c = count_types(_bodies[r["number"]], r["author"])
    r["human_review_comments"] = c["marker"]
    FIX["prs"] += 1; FIX["login_published"] += r["human_review_comments_published"]
    for k in ("marker", "machine", "rubric", "ai_labelled"): FIX[k] += c[k]
    FIX["login_full"] += c["login"]
    for w, v in c["by_login"].items():
        for i in range(3): BY_LOGIN[w][i] += v[i]
humans = [r for r in rows if not r["author_is_bot"]]


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(100 * (c - h), 1), round(100 * (c + h), 1))


def fam(r):
    f = r["model_family"]
    return "multiple" if f.startswith("multiple:") else f


def summarize(group):
    landed = [r for r in group if r["outcome"] in ("merged", "bors")]
    closed = [r for r in group if r["outcome"] == "closed"]
    n = len(landed) + len(closed)
    lo, hi = wilson(len(landed), n)
    ttm = [r["time_to_merge_days"] for r in landed if r["time_to_merge_days"] is not None]
    hc = [r["human_review_comments"] for r in group]
    return {"prs": len(group), "open": len(group) - n, "resolved_n": n, "landed": len(landed),
            "merge_rate": round(100 * len(landed) / n, 1) if n else None, "ci95": [lo, hi],
            "median_ttm_days": round(statistics.median(ttm), 2) if ttm else None,
            "median_human_comments": statistics.median(hc) if hc else None}


def table(groups, label):
    out = [f"| {label} | PRs | open | resolved n | landed | merge rate | Wilson 95% | median days to merge | median human review comments |",
           "|---|---|---|---|---|---|---|---|---|"]
    stats = {}
    for k in sorted(groups, key=lambda k: -len(groups[k])):
        s = summarize(groups[k]); stats[k] = s
        mr = f"{s['merge_rate']}%" if s["merge_rate"] is not None else "–"
        ci = f"{s['ci95'][0]}–{s['ci95'][1]}%" if s["ci95"][0] is not None else "–"
        out.append(f"| {k} | {s['prs']} | {s['open']} | {s['resolved_n']} | {s['landed']} | {mr} | {ci} | {s['median_ttm_days']} | {s['median_human_comments']} |")
    return "\n".join(out), stats


def by(pred_rows, key):
    g = defaultdict(list)
    for r in pred_rows:
        g[key(r)].append(r)
    return g


t_fam, s_fam = table(by([r for r in humans if r["declared"]], fam), "declared family (all samples)")
t_repo, s_repo = table(by(humans, lambda r: f"{r['repo']} · {'declared' if r['declared'] else 'undeclared'}"), "repo · declaration")
base = [r for r in humans if "baseline" in r["samples"]]
t_base, s_base = table(by(base, lambda r: f"{r['repo'].split('/')[1]} · {'declared' if r['declared'] else 'undeclared'}"), "baseline sample: repo · declaration")
t_basefam, s_basefam = table(by(base, lambda r: "declared (any)" if r["declared"] else "undeclared"), "baseline sample, pooled")

json.dump({"by_family": s_fam, "by_repo": s_repo, "baseline_by_repo": s_base, "baseline_pooled": s_basefam,
           "n_rows": len(rows), "n_bot_authored": len(rows) - len(humans)},
          open(os.path.join(HERE, "stats.json"), "w"), indent=1, sort_keys=True)

tc = [r for r in humans if r["repo"] == "TauCetiProject/TauCeti"]
med = lambda xs: statistics.median(xs) if xs else None
tc_pub, tc_new = [r["human_review_comments_published"] for r in tc], [r["human_review_comments"] for r in tc]
by_login_tbl = "\n".join(
    ["| login | comments the login rule called human | of those: carry a tauceti marker (rubric engine) | no marker |", "|---|---|---|---|"] +
    [f"| {w} | {v[2]} | {v[1]} | {v[0]} |" for w, v in sorted(BY_LOGIN.items(), key=lambda kv: (-kv[1][2], kv[0]))[:8]] +
    [f"| all {len(BY_LOGIN)} non-bot, non-author logins | {FIX['login_full']} | {FIX['machine']} | {FIX['marker']} |"])
grp = lambda key: {k: [x["human_review_comments_published"] for x in g] for k, g in by(tc, key).items()}
cmp_rows = []
for k, g in sorted(by(tc, lambda r: "declared" if r["declared"] else "undeclared").items()):
    cmp_rows.append(f"| TauCeti · {k} | {len(g)} | {med([x['human_review_comments_published'] for x in g])} | {med([x['human_review_comments'] for x in g])} |")
cmp_rows.append(f"| TauCeti · all | {len(tc)} | {med(tc_pub)} | {med(tc_new)} |")
cmp_tbl = "\n".join(["| group (non-bot-authored PRs) | PRs | median human review comments, login rule (before) | median, marker rule (after) |", "|---|---|---|---|"] + cmp_rows)

md = f"""# REPORT-FIELD: AI-declared PRs by other contributors in the formal-math lane

Generated by `field/report.py` from `field/prs.jsonl` ({len(rows)} PRs; {len(rows) - len(humans)} bot-authored PRs are
excluded from every table below, leaving {len(humans)}). Collected by `field/collect.py`; raw GraphQL pages are
cached in `field/raw/` (re-running makes no API calls). Collected 2026-11-25.

## Correction: reviewer type is set by comment marker, not login (2026-11-25)
**What was wrong.** The first version counted every comment by a non-bot account other than the PR author as a
human review comment, and treated `sqrt-of-2` (a student account) as human. TauCeti's rubric engine posts its
output under maintainers' own accounts; the comment body starts with `<!--tauceti-rubric:NAME-->` and names the
reviewing model. The original `field/raw/` pages carried logins only, so the markers could not be seen.
**What changed.** `field/collect_bodies.py` fetched the comment bodies for the {FIX['prs']} TauCeti PRs (read-only
GraphQL, new dated raw dir `field/raw-bodies-2026-11-25/`, sealed in `SHA256SUMS`, see `CHANGES.md`). `field/tauceti_types.py`
types each comment: any `<!--tauceti-` marker means rubric-engine output. The three PRs with over 100 reviews
(#44624, #44626, #44637) are paged in full (the first-page-only cap hid part of their review rows).
Source: `field/raw-bodies-2026-11-25/`, reproduced by `python3 -I field/report.py`.

Before and after, TauCeti PRs in this sample ({FIX["prs"]} PRs incl. bot-authored; non-author, non-bot logins):
* "human" review comments, published version (login rule, first 60 issue comments / 40 reviews per PR): **{FIX['login_published']}**.
* Same login rule over the full bodies (no caps): **{FIX['login_full']}**. The gap to the line above is the old caps, not the fix.
* Marker rule: **{FIX['marker']}** carry no tauceti marker; **{FIX['machine']}** do (of which {FIX['rubric']} contain a rubric marker). Of the {FIX['marker']} unmarked
  comments, {FIX['ai_labelled']} self-label as AI (`:robot:`, "Claude says"). So at most {FIX['marker'] - FIX['ai_labelled']} comments in the sample could be human-typed, and nothing proves those are.
* `sqrt-of-2`: {BY_LOGIN['sqrt-of-2'][2]} comments under the login rule, {BY_LOGIN['sqrt-of-2'][1]} with a marker, {BY_LOGIN['sqrt-of-2'][0]} without.

{by_login_tbl}

{cmp_tbl}

The tables below use the marker rule for TauCeti rows. Rows for the other six repos still use the login rule,
because they have no marker to test; their "human" counts may include AI output that nothing labels.

## Sampling (read this before any number)
Per repo (TauCeti, mathlib4, formal-conjectures, cslib, FLT, mpmath, sympy), all excluding `author:weiscadence`:
1. **keyword**: four GitHub PR searches, one per keyword group (`Claude|Copilot|Codex`, `ChatGPT|GPT-5|Gemini`,
   `Aristotle|AlphaProof|LLM`, `"Generated with"|"AI-assisted"|"AI generated"`), best-match order, first 50 each.
2. **label**: `label:LLM-generated` (exists in mathlib4 only), first 50.
3. **baseline**: newest 100 PRs created 2026-06-01..2026-11-20, no keyword filter.
Global cap 1500 unique PRs (hit at 1496; nothing was dropped by the cap). Keyword hits are
**not** a random sample of AI PRs: search relevance order favours PRs that say the word many times. Only the
baseline sample is unselected, so **the declared-vs-undeclared comparison should be read from the baseline
tables**. The family and repo tables pool all three samples.

## Detection (evidence only)
A PR is *declared* if, in this order: a commit or body `Co-authored-by:` trailer names an AI tool; a body or
commit says "Generated/Written/Assisted with|by <tool>"; a body line names a tool next to usage words (used,
with, generated, assisted, ...); it carries an LLM label; or the author is a Copilot bot. The verbatim evidence
string and where it came from are in each row (`evidence`, `evidence_where`). Everything else is `undeclared`.
Writing style is never used. A seeded audit of 40 declared rows (`field/audit.py`) found 39 genuine and 1 false
positive (FLT#856: release notes listing an "AI agent guidelines" PR), so precision is roughly 97% on that sample.
Recall is not measured: a PR whose AI note uses words outside the patterns is counted as undeclared.

"Outcome": merged; `bors` = closed with a `[Merged by Bors]` title (mathlib4 style); closed; open. Merge rate =
(merged + bors) / (merged + bors + closed); open PRs are excluded from n. Human review comments = issue comments
plus review comments (or 1 per non-empty review body) by non-bot accounts other than the author, **excluding comments
with a `<!--tauceti-` marker (TauCeti rows only; see the correction above)**. Other repos: capped at the first 60
comments / 40 reviews (rows with `truncated_counts` hit the cap); TauCeti rows are counted over the full bodies.

## Baseline sample (unselected newest 100 per repo): declared vs undeclared
{t_basefam}

{t_base}

## By declared model family (all samples, declared only)
{t_fam}

## By repo and declaration (all samples)
{t_repo}

## What this does and doesn't show
* The pooled baseline gap (declared above undeclared) is confounded by repo mix: TauCeti's baseline is 75%
  declared with a 97% merge rate, while sympy/formal-conjectures undeclared PRs merge less. Inside single repos
  the intervals overlap everywhere except cslib, where undeclared PRs merged more (100%, n=34, vs 78%, n=9).
  No claim that declaring, or any tool, raises merge rate is supported.
* TauCeti has no structured AI-declaration field in the bodies sampled (`field/tauceti_fields.py`); its
  declarations are mostly `Co-authored-by` trailers.
* Two accounts are treated as bots although GitHub types them as users: `tauceti-ai-for-science` and
  `leanprover-radar` (judgement from the names). `sqrt-of-2` is no longer counted as human on TauCeti PRs:
  its comments are typed by marker (see the correction section above), which makes the earlier "human" count wrong, not borderline.
* TauCeti's "human review comments" is now close to zero by construction: the maintainers' review activity on these PRs
  is rubric-engine output posted under their accounts. That says the review is machine-run, not that no human read it
  (a maintainer chose to run and post it).
* Every rate above has its n next to it. Rows with resolved n under ~20 have intervals too wide to rank.
* Family labels come from the tool the PR names. "claude" pools every Claude model and Claude Code, and
  "codex/openai" pools Codex, ChatGPT and GPT-x. Many PRs name several tools; those are under "multiple".
* Keyword-sample merge rates are biased toward whatever search relevance favours. Use them for "who declares
  what, where", not for comparing tools.
"""
open(os.path.join(HERE, "REPORT-FIELD.md"), "w").write(md)
print(json.dumps(s_basefam), json.dumps({k: (v["merge_rate"], v["resolved_n"], v["ci95"]) for k, v in s_fam.items()}))
