"""Type TauCeti review comments by BODY MARKER (not login). Reads field/raw-bodies-2026-11-25/ only.

A comment whose body carries any `<!--tauceti-...-->` marker (rubric, reply, meta, scoreboard,
review-batch) is rubric-engine output, whoever's account posted it. Everything else by a non-bot,
non-author account is "typed" (human or self-labelled AI; no marker proves a human typed it).
Counting rules mirror collect.py:record() so the only difference between the two methods is the marker test.
"""
import glob, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from collect import is_bot  # same login-based bot test the original counts used

MARK = re.compile(r"<!--tauceti-")  # rubric, reply, meta, scoreboard, review-batch, superseded, ...
AI_LABEL = re.compile(r"(?i):robot:|🤖|\bAI review\b|AI-generated|AI-assisted|assistance of an AI|\bClaude says\b")  # subset of pipeline/extract.py AI_LABEL
RUBRIC = re.compile(r"<!--tauceti-rubric:")


def load():
    prs, reviews = {}, {}
    for f in sorted(glob.glob(os.path.join(HERE, "raw-bodies-2026-11-25", "*.json"))):
        d = json.load(open(f))
        if os.path.basename(f).startswith("reviews-"):
            reviews[d["number"]] = d["nodes"]; continue
        for k, v in d["data"]["repository"].items():
            prs[int(k[1:])] = v
    for n, nodes in reviews.items():  # PRs with >100 reviews: replace the truncated first page
        prs[n]["reviews"]["nodes"] = nodes
    return prs


def count(pr, author):
    """-> dict(login=<old rule on full bodies>, marker=<new rule>, machine=<comments with a marker by non-bot logins>,
    by_login: {login: [typed_marker, machine, login_rule]})"""
    out = dict(login=0, marker=0, machine=0, rubric=0, ai_labelled=0, by_login={})
    def add(who, typed_login, typed_marker, machine, rubric, ai=0):
        b = out["by_login"].setdefault(who, [0, 0, 0])
        b[0] += typed_marker; b[1] += machine; b[2] += typed_login
        out["login"] += typed_login; out["marker"] += typed_marker; out["machine"] += machine; out["rubric"] += rubric
        out["ai_labelled"] += ai
    for c in pr["comments"]["nodes"]:
        a = c["author"]
        if is_bot(a) or a["login"] == author: continue
        m = bool(MARK.search(c["body"] or ""))
        add(a["login"], 1, 0 if m else 1, 1 if m else 0, 1 if RUBRIC.search(c["body"] or "") else 0,
            1 if (not m and AI_LABEL.search(c["body"] or "")) else 0)
    for r in pr["reviews"]["nodes"]:
        a = r["author"]
        if is_bot(a) or a["login"] == author: continue
        inline = [x["body"] or "" for x in r["comments"]["nodes"]]
        body = (r["body"] or "").strip()
        n_inline = r["comments"]["totalCount"]
        login_n = max(n_inline, 1 if body else 0)
        m_inline = sum(bool(MARK.search(b)) for b in inline)
        # total may exceed fetched nodes only if >100 inline in one review (none observed; asserted in report.py)
        marker_n = max(n_inline - m_inline, 1 if (body and not MARK.search(body)) else 0)
        mach = login_n - marker_n
        rub = sum(bool(RUBRIC.search(b)) for b in inline) + (1 if RUBRIC.search(body) else 0)
        ai = sum(1 for b in inline if not MARK.search(b) and AI_LABEL.search(b)) + (1 if body and not MARK.search(body) and AI_LABEL.search(body) else 0)
        add(a["login"], login_n, marker_n, mach, rub, ai)
    return out
