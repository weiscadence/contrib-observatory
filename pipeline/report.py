#!/usr/bin/env python3
"""Step 5: REPORT.in.md -> REPORT.md. Tables are rendered from out/tables.json at
<!--table:NAME--> markers; prose numbers are <!--n:...--> tags filled afterwards by
scripts/stamp-numbers.py against out/metrics.json. Nothing in REPORT.md is typed by hand.
"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("OBS_OUT", f"{ROOT}/out")
REPORT = os.environ.get("OBS_REPORT", f"{ROOT}/REPORT.md")
T = json.load(open(f"{OUT}/tables.json"))


def ci(x): return "n/a" if x[0] is None else f"{x[0]}–{x[1]}"
def v(x): return "n/a" if x is None else str(x)


def cell(k, n, c, small):
    """k/n pct% (Wilson lo–hi); n < 5 cells are marked, not interpreted."""
    if not n: return "·"
    return f"{k}/{n} {round(100 * k / n)}% ({ci(c)})" + (" **too small**" if small else "")


def fr(r):
    if r["friction_mean"] is None: return "n/a"
    return f"{r['friction_mean']} ({ci(r['friction_ci'])})" + (" **too small**" if r["small_fr"] else "")


def rt(r): return f"{r['rate']}% ({ci(r['ci'])})" + (" **too small**" if r["small_rate"] else "") if r["resolved"] else "n/a **too small**"


def outcomes(rows, first="author model", month=False):
    return md(([ "month opened"] if month else []) + [first, "PRs", "landed", "closed", "open", "merge rate, resolved (Wilson 95%)",
              "reviewed PRs", "mean open asks (bootstrap 95%)", "zero-ask share (Wilson 95%)"],
              [([r["month"]] if month else []) + [r["group"], r["n"], r["landed"], r["closed"], r["open"], rt(r), r["reviewed"], fr(r),
               cell(r["zero"], r["reviewed"], r["zero_ci"], r["small_fr"]) if r["reviewed"] else "n/a **too small**"] for r in rows])


def grid(rows):
    return md(["author model", "reviewer", "rubric comments (n)", "flagged (Wilson 95%)", "PRs in cell", "share of author's reviewed PRs (Wilson 95%)"],
              [[r["author"], r["reviewer"], r["comments"], cell(r["flagged"], r["comments"], r["flagged_ci"], r["small_c"]), r["prs"],
                cell(r["prs"], r["author_prs"], r["prs_ci"], r["small_p"])] for r in rows])


def md(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] +
                     ["| " + " | ".join(map(str, r)) + " |" for r in rows])


RENDER = {
    "by_repo": lambda: md(["repo", "PRs", "landed", "closed", "open", "merge rate %", "95% CI"],
                          [[r["group"], r["n"], r["landed"], r["closed"], r["open"], v(r["rate"]), ci(r["ci"])] for r in T["by_repo"]]),
    "by_reviewer_type": lambda: md(["reviewer type (PR level)", "PRs", "landed", "closed", "open", "merge rate %", "95% CI"],
                                   [[r["group"], r["n"], r["landed"], r["closed"], r["open"], v(r["rate"]), ci(r["ci"])] for r in T["by_reviewer_type"]]),
    "classes": lambda: md(["class", "findings", "distinct PRs", "from ai_rubric", "from ai_assisted", "from human"],
                          [[r["cls"], r["findings"], r["prs"], r["ai_rubric"], r["ai_assisted"], r["human"]] for r in T["classes"]]),
    "trend": lambda: md(["month opened", "PRs", "landed", "closed", "open", "merge rate %", "95% CI", "reviewed PRs",
                         "mean open asks", "95% CI", "TauCeti PRs", "TauCeti mean asks", "95% CI"],
                        [[r["month"], r["n"], r["landed"], r["closed"], r["open"], v(r["rate"]), ci(r["rate_ci"]), r["reviewed"],
                          v(r["friction_mean"]), ci(r["friction_ci"]), r["tauceti_n"], v(r["tauceti_friction_mean"]), ci(r["tauceti_ci"])]
                         for r in T["trend"]]),
    "gold": lambda: md(["class", "gold support", "predicted", "correct", "precision %", "recall %"],
                       [[r["cls"], r["support"], r["predicted"], r["tp"], v(r["precision"]), v(r["recall"])] for r in T["gold"]]),
    "gold_confusion": lambda: md(["gold -> predicted", "count"], T["gold_confusion"]),
    "author_model": lambda: md(["author model (exact id)", "family", "PRs", "from PR body", "from backfill (proven)"],
                               [[r["model"], r["family"], r["n"], r["from_body"], r["from_backfill"]] for r in T["author_model"]]),
    "author_likely": lambda: md(["likely (not proven; kept apart)", "PRs"], [[r["model"], r["n"]] for r in T["author_likely"]]),
    "author_family_outcomes": lambda: outcomes(T["author_family_outcomes"], "author family"),
    "author_exact_outcomes": lambda: outcomes(T["author_exact_outcomes"], "author model (exact id)"),
    "author_month": lambda: outcomes(T["author_month"], "author family", month=True),
    "author_classes": lambda: md(["finding class (k/n of the group's asks)"] + [f"{g} (asks {t})" for g, t in zip(T["author_classes"]["groups"], T["author_classes"]["totals"])],
                                 [[r["cls"]] + [cell(c["k"], c["n"], c["ci"], c["small"]) for c in r["cells"]] for r in T["author_classes"]["rows"]]),
    "author_x_reviewer_family": lambda: grid(T["author_x_reviewer_family"]),
    "author_x_reviewer_month": lambda: md(["comment month", "author family", "reviewer vendor", "rubric comments (n)", "flagged (Wilson 95%)"],
                                          [[r["month"], r["author"], r["reviewer"], r["comments"], cell(r["flagged"], r["comments"], r["flagged_ci"], r["small"])]
                                           for r in T["author_x_reviewer_month"]]),
    "trend_note": lambda: trend_note(),
    "ci_rules": lambda: md(["Lean repo", "CI type-checks", "CI rejects sorry", "workflow", "landed PRs"],
                           [[r["repo"], r["typecheck"], r["sorry_blocked"], r["workflow"], r["lean_landed"]] for r in T["ci_rules"]]),
    "verified_evidence": lambda: md(["PR", "strict (type-checked + sorry gate)", "repo rejects sorry", "sorry lines added", "type-check run"],
                                    [[r["key"], r["strict"], r["sorry_blocked"], v(r["sorry_added"]), r["run"]] for r in T["verified_evidence"]]),
    "resolution_human": lambda: md(["reviewer type", "inline threads", "resolved", "unresolved", "unknown (no thread data)"],
                                   [[r["type"], r["threads"], r["resolved"], r["unresolved"], r["unknown"]] for r in T["resolution_human"]]),
    "rubric_by_login": lambda: md(["login", "rubric-engine comments (marker)", "other comments, non-rubric", "of those: typed human / ai_assisted"],
                                  [[r["who"], r["rubric"], r["other"], r["human_typed"]] for r in T["rubric_by_login"]]),
    "reviewer_models": lambda: md(["reviewer model", "rubric comments (n)", "PRs", "rubrics", "request_changes", "of which block",
                                   "now ✅ (approve)", "approve % (Wilson 95%)", "first seen", "last seen"],
                                  [[r["model"], r["n"], r["prs"], r["rubrics"], r["request"], r["block"], r["approve"],
                                    f"{r['approve_pct']} ({ci(r['approve_ci'])})", r["first_at"], r["last_at"]] for r in T["reviewer_models"]]),
    "model_rubric": lambda: md(["rubric (flagged/n)"] + T["model_rubric"]["models"],
                               [[r["rubric"]] + [f"{a}/{b}" if b else "·" for a, b in r["cells"]] for r in T["model_rubric"]["rows"]]),
    "author_x_reviewer": lambda: grid(T["author_x_reviewer"]),
    "snapshot_diff": lambda: snapshot_diff(),
}


def trend_note():
    """Name every pair of months whose 95% intervals do not overlap; no pair -> say no trend shown."""
    out = []
    for key, label in (("rate_ci", "merge rate"), ("friction_ci", "mean open asks"), ("tauceti_ci", "TauCeti mean asks")):
        rs = [r for r in T["trend"] if r[key][0] is not None]
        dis = [f"{a['month']} vs {b['month']}" for i, a in enumerate(rs) for b in rs[i + 1:]
               if a[key][1] < b[key][0] or b[key][1] < a[key][0]]
        out.append(f"{label}: " + (("non-overlapping months " + ", ".join(dis)) if dis else "all month intervals overlap (no difference shown)"))
    return "; ".join(out) + "."

def snapshot_diff():
    """Pinned vs refreshed snapshot (out/snapshot-diff.json from pipeline/snapdiff.py)."""
    p = f"{OUT}/snapshot-diff.json"
    d = json.load(open(p)) if os.path.exists(p) else {}
    if not d.get("new"): return "No refreshed snapshot present (`make refresh` writes `raw/snapshot-YYYY-MM-DD/`)."
    rows = [["snapshot", d["old"], d["new"]], ["ledger generated", d["old_generated"], d["new_generated"]],
            ["external PRs", d["old_prs"], d["new_prs"]], ["review rows", d["old_rows"], d["new_rows"]]]
    ch = ", ".join(f"{k} {a}→{b}" for k, a, b in d["bucket_changes"]) or "none"
    return md(["", "pinned", "refreshed"], rows) + (
        f"\n\nPRs added: {', '.join(d['prs_added']) or 'none'}. Removed: {', '.join(d['prs_removed']) or 'none'}. "
        f"Outcome changes: {ch}. Review rows added {d['rows_added']}, removed {d['rows_removed']} "
        f"(a removed row is usually an in-place edit). Refreshed inline rows: {d['new_inline']}, "
        f"with thread id {d['new_inline_with_thread']}, resolved {d['new_inline_resolved']}.")


src = open(f"{ROOT}/REPORT.in.md").read()
out = re.sub(r"<!--table:(\w+)-->", lambda m: f"<!--table:{m.group(1)} (generated)-->\n" + RENDER[m.group(1)](), src)
open(REPORT, "w").write(out)
print("rendered REPORT.md (tables); next: stamp-numbers")
