#!/usr/bin/env python3
"""Step 2: raw review rows -> comments (typed by reviewer) -> findings and rubric threads.

Input : raw/snapshot/{pr-ledger.json,reviews.jsonl}, raw/pr-meta.json
Output: out/comments.jsonl, out/findings.jsonl, out/threads.jsonl, out/prs.jsonl
Deterministic: no clock, no network, stable sort orders. Definitions: SCHEMA.md.
"""
import glob, hashlib, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAP = os.environ.get("OBS_SNAPSHOT", f"{ROOT}/raw/snapshot")
OUT = os.environ.get("OBS_OUT", f"{ROOT}/out")
EXTRACT_VERSION = "extract-v4"  # v4: author_model joins the provenance backfill; v3: reviewer_model from the tauceti-meta runs blob

# logins that post as agents without a [bot] suffix (observed in review threads)
AGENT_LOGINS = {"tauceti-ai-for-science", "mccorvie-agent", "frederic-mahe-bot"}
LEAN_REPOS = {"TauCetiProject/TauCeti", "leanprover/cslib", "Verified-zkEVM/clean",
              "google-deepmind/formal-conjectures", "leanprover-community/physlib",
              "ImperialCollegeLondon/FLT"}
RUBRIC = re.compile(r"<!--tauceti-rubric:([\w-]+)-->")
REPLY = re.compile(r"<!--tauceti-reply")
META = re.compile(r"<!--tauceti-(meta|scoreboard|review-batch)")
META_BLOB = re.compile(r"<!--tauceti-meta:v1 (\{.*?\})-->", re.S)
BATCH = re.compile(r"<!--tauceti-review-batch:([0-9a-f]+)-->")
AI_LABEL = re.compile(r"(?i):robot:|🤖|\bAI review\b|AI-generated|AI-assisted|assistance of an AI|"
                      r"on [\w' ]+ behalf|Claude\+Codex|\bclaude-[\w.-]+")
VERDICT = re.compile(r"###\s*(✅|🟡|⛔)\s*([\w-]+)")
MODEL_IN_BODY = re.compile(r"`((?:pi-)?(?:codex|claude)/[\w.-]+|gpt-[\w.-]+)`")
AUTHOR_MODEL = re.compile(r"\b(claude-(?:opus|sonnet|haiku|fable)-[\d-]+|gpt-\d[\w.-]*|kimi-k\d[\w.-]*)\b")
BACKFILL = sorted(glob.glob(f"{ROOT}/raw/provenance-backfill-*.jsonl"))


def model_family(m):
    """claude-opus-5-5 -> opus; 'multiple:a,b' -> mixed; unknown -> unknown. Exact ids stay in author_model."""
    if m == "unknown": return "unknown"
    if m.startswith("multiple:"): return "mixed"
    mm = re.match(r"(claude-(?:opus|sonnet|haiku|fable)|gpt|kimi)", m)
    return mm.group(1).replace("claude-", "") if mm else "other"


BULLET = re.compile(r"^\s*- `[^`]+`\s*[—-]")


def sid(*parts):
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:12]


def run_info(body):
    """(model, source, run_verdict, submitted_by) for a rubric comment.
    Primary source: the machine-written meta blob (`runs[0].provider/model`), present in every rubric
    comment including ones later edited to a bare ✅. Fallback: the backticked model in the heading."""
    mb = META_BLOB.search(body); runs, sub = [], None
    if mb:
        try: d = json.loads(mb.group(1)); runs, sub = d.get("runs") or [], d.get("submitted_by")
        except ValueError: pass
    models = sorted({f"{r['provider']}/{r['model']}" for r in runs if r.get("model")})
    if len(models) == 1:
        return models[0], "meta", (runs[0].get("verdict") or None), sub
    mm = MODEL_IN_BODY.search(body)
    return (mm.group(1) if mm else None), ("heading" if mm else None), None, sub


def reviewer_type(who, body):
    """(type, confidence). Order: content markers beat login heuristics."""
    if not body.strip(): return "empty", "high"
    # rubric and reply comments also carry a tauceti-meta blob, so test them before META
    if RUBRIC.search(body): return "ai_rubric", "high"
    if REPLY.search(body): return "ai_rubric_reply", "high"
    if META.search(body): return "machine_meta", "high"
    if who.endswith("[bot]") or who in AGENT_LOGINS: return "bot", "medium"
    if AI_LABEL.search(body): return "ai_assisted", "medium"
    return "human", "medium"  # no marker proves a human typed it; absence of AI label is all we have


def main():
    led = json.load(open(f"{SNAP}/pr-ledger.json"))
    # a refreshed snapshot carries its own pr-meta.json; the pinned one uses raw/pr-meta.json
    meta = json.load(open(f"{SNAP}/pr-meta.json" if os.path.exists(f"{SNAP}/pr-meta.json") else f"{ROOT}/raw/pr-meta.json"))
    rows = [json.loads(l) for l in open(f"{SNAP}/reviews.jsonl")]
    rows.sort(key=lambda r: (r["repo"], r["pr"], r["at"] or "", r["who"], r["kind"], r["path"] or "", r["body"]))
    os.makedirs(OUT, exist_ok=True)

    comments, findings = [], []
    for r in rows:
        body = r["body"] or ""
        t, conf = reviewer_type(r["who"], body)
        m = RUBRIC.search(body); v = VERDICT.search(body)
        rmodel, rsrc, rverd, rsub = run_info(body) if (t in ("ai_rubric", "ai_rubric_reply")) else (None, None, None, None)
        c = dict(id=sid(r["repo"], r["pr"], r["who"], r["kind"], r["at"], r["path"], body),
                 repo=r["repo"], pr=r["pr"], who=r["who"], kind=r["kind"], state=r["state"],
                 path=r["path"], at=r["at"], reviewer_type=t, reviewer_conf=conf,
                 rubric=m.group(1) if m else None, verdict={"✅": "pass", "🟡": "request", "⛔": "block"}.get(v.group(1)) if v else None,
                 reviewer_model=rmodel, reviewer_model_src=rsrc, run_verdict=rverd, submitted_by=rsub, batch=(BATCH.search(body) or [None, None])[1],
                 gh_id=r.get("id"), review_id=r.get("review_id"), in_reply_to=r.get("in_reply_to"),
                 thread_id=r.get("thread_id"), thread_resolved=r.get("resolved"))
        comments.append(c)
        # findings: flagged rubric comments -> one per bullet; human/ai_assisted text -> one per comment
        if t == "ai_rubric" and c["verdict"] in ("request", "block"):
            text = body.split("Reply in this thread")[0]
            bullets = [l.strip() for l in text.splitlines() if BULLET.match(l)]
            if not bullets:
                paras = [p.strip() for p in RUBRIC.sub("", VERDICT.sub("", text)).split("\n\n") if p.strip()]
                bullets = paras[1:2] or paras[:1]
            for i, b in enumerate(bullets):
                findings.append(dict(id=sid(c["id"], i), comment=c["id"], repo=c["repo"], pr=c["pr"],
                                     reviewer_type=t, who=c["who"], at=c["at"], rubric=c["rubric"],
                                     severity=c["verdict"], thread_id=None, thread_resolved=None, kind=c["kind"],
                                     text=b[:1500]))
        elif t in ("human", "ai_assisted", "bot") and body.strip():
            findings.append(dict(id=sid(c["id"], 0), comment=c["id"], repo=c["repo"], pr=c["pr"],
                                 reviewer_type=t, who=c["who"], at=c["at"], rubric=None,
                                 severity="changes_requested" if r["state"] == "CHANGES_REQUESTED" else "comment",
                                 thread_id=c["thread_id"], thread_resolved=c["thread_resolved"], kind=c["kind"],
                                 text=body.strip()[:1500]))

    # rubric threads: (repo, pr, rubric); comments in time order
    th = {}
    for c in comments:
        if c["reviewer_type"] == "ai_rubric" and c["rubric"]:
            th.setdefault((c["repo"], c["pr"], c["rubric"]), []).append(c)
    led_by = {f"{p['repo']}#{p['num']}": p for p in led["prs"] if not p["own"]}
    threads = []
    for (repo, pr, rub), cs in sorted(th.items()):
        vs = [c["verdict"] for c in cs]
        bucket = led_by[f"{repo}#{pr}"]["bucket"]
        if vs[-1] == "pass": status = "resolved"
        elif bucket == "open": status = "open"
        else: status = "never_resolved"
        strict = any(vs[i] == "pass" and any(x != "pass" for x in vs[i + 1:]) for i in range(len(vs)))
        threads.append(dict(repo=repo, pr=pr, rubric=rub, n_comments=len(cs), verdicts=vs,
                            blocked=("block" in vs), status=status,
                            recurred_loose=len(cs) >= 2, recurred_strict=strict))

    # provenance backfill (raw/provenance-backfill-*.jsonl, newest wins): proven -> author_model when the
    # PR body names none; likely -> author_model_likely only; unknown stays unknown
    backfill = {}
    for f in BACKFILL:
        for l in open(f):
            r = json.loads(l); backfill[r["key"]] = r
    prs = []
    for k, p in sorted(led_by.items()):
        m = meta.get(k, {})
        cs = [c for c in comments if f"{c['repo']}#{c['pr']}" == k]
        rev = [c for c in cs if c["reviewer_type"] in ("ai_rubric", "human", "ai_assisted", "bot", "ai_rubric_reply")]
        first = min((c["at"] for c in rev if c["at"]), default=None)
        first_h = min((c["at"] for c in cs if c["reviewer_type"] in ("human", "ai_assisted") and c["at"]), default=None)
        pth = [t for t in threads if f"{t['repo']}#{t['pr']}" == k]
        types = {c["reviewer_type"] for c in rev}
        rtype = ("ai_rubric" if "ai_rubric" in types else "human" if "human" in types else
                 "ai_assisted" if "ai_assisted" in types else "bot" if "bot" in types else "none")
        models = sorted(set(AUTHOR_MODEL.findall(m.get("body", ""))))
        bf = backfill.get(k, {})
        if models:
            am = models[0] if len(models) == 1 else "multiple:" + ",".join(models); am_src = "pr_body"
        elif bf.get("confidence") == "proven":
            am = bf["model"]; am_src = "backfill_proven"
        else:
            am = "unknown"; am_src = None
        likely = bf["model"] if bf.get("confidence") == "likely" and am == "unknown" else None
        human_approved = any(c["state"] == "APPROVED" and c["reviewer_type"] in ("human", "ai_assisted") for c in cs)
        prs.append(dict(key=k, repo=p["repo"], num=p["num"], url=p["url"], author=p["author"], bucket=p["bucket"],
                        via=p["via"], merger=p["merger"], merger_is_bot=p["by_bot"],
                        created_at=m.get("created_at"), closed_at=m.get("closed_at"),
                        month=(m.get("created_at") or "unknown")[:7], size=(m.get("additions", 0) + m.get("deletions", 0)),
                        lean=p["repo"] in LEAN_REPOS, reviewer_type=rtype, first_review_at=first,
                        first_human_review_at=first_h,
                        rubric_rounds=max((t["n_comments"] for t in pth), default=0),
                        human_review_days=len({c["at"][:10] for c in cs if c["reviewer_type"] in ("human", "ai_assisted") and c["at"]}),
                        human_approved=human_approved,
                        author_model=am, author_model_source=am_src, author_family=model_family(am),
                        author_model_likely=likely, author_family_likely=(model_family(likely) if likely else None),
                        author_model_backfill_conflict=bool(models and bf.get("confidence") == "proven" and bf["model"] != am),
                        reviewer_models=sorted({c["reviewer_model"] for c in cs if c["reviewer_type"] == "ai_rubric" and c["reviewer_model"]})))

    def dump(name, xs):
        with open(f"{OUT}/{name}", "w") as fh:
            for x in xs: fh.write(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n")
    dump("comments.jsonl", comments); dump("findings.jsonl", findings)
    dump("threads.jsonl", threads); dump("prs.jsonl", prs)
    print(f"[{EXTRACT_VERSION}] comments {len(comments)}  findings {len(findings)}  threads {len(threads)}  prs {len(prs)}")


if __name__ == "__main__":
    main()
