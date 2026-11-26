#!/usr/bin/env python3
"""Build dist-public/: the shareable copy of this project (see PRIVACY.md, LICENSE-DATA.md).

What changes relative to the working tree:
  * left out: provenance/ (cites the operator's private session logs), out-refreshed/, pipeline/refresh.sh;
  * left out: every raw GitHub page (PR bodies, commit messages, comment text written by other people). Only the
    SHA256SUMS seals, the sample lists and the fetch scripts ship, so the text can be refetched from GitHub;
  * left out: gold/blind-packet*.md (they quote review comments);
  * in every JSON/JSONL table: free-text fields (text, body, title, message, and PR-row `evidence`) become
    `<field>_sha1` (12 hex) + `<field>_len`; third-party GitHub logins become `user_<10 hex>` (sha256 of the login, so
    the mapping is stable across files and can be rebuilt from public data: pseudonymous, not anonymous);
  * in Markdown: the same login replacement;
  * raw/provenance-backfill-*.jsonl: evidence text and session references become "redacted" (pipeline reads only
    key, model, confidence).
The operator accounts (weiscadence, jiggy-cadence) are named, by the operator's choice (PRIVACY.md).

Then a leak check that fails the build on: a private pattern in any file (JSON included); a third-party login left
in any non-code file; any free-text field left in a table; any raw page left behind; a bench file without the
canary. It also writes dist-public/PUBLIC-MANIFEST.txt (every file, size, sha256).
"""
import glob, hashlib, json, os, re, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist-public")
KEEP = ["README.md", "PRIVACY.md", "SCHEMA.md", "CHANGES.md", "REPORT.md", "REPORT.in.md", "FIELD.md", "FIELD.in.md",
        "Makefile", "LICENSE", "LICENSE-DATA.md", "FETCH.md", "pipeline", "field", "gold", "raw", "out", "bench"]
PRIVATE = re.compile(r"/home/|\.openclaw|agent:main|session:[a-z]|sessions_(search|history)|subagent|telegram|"
                     r"\bEC2\b|vCPU|ghp_[A-Za-z0-9]|github_pat_|sk-ant-|\bcadence-[a-z]+-session", re.I)
OWN = {"weiscadence", "jiggy-cadence"}
TEXT_KEYS = {"text", "body", "title", "message"}
OWNERS = {"TauCetiProject", "google-deepmind", "leanprover-community", "leanprover", "ImperialCollegeLondon",
          "Verified-zkEVM", "mpmath", "sympy", "ArtBlocks", "otter-sec", "FormalFrontier"}
CANARY = "RBB-CANARY 3f6c1e2a-9b7d-4c55-a1e8-0d2b6f94c7aa"


def h(s, n=12): return hashlib.sha256(s.encode()).hexdigest()[:n]


def logins():
    """Every third-party login the tables know about (authors, commenters, mergers, rubric submitters)."""
    L = set()
    def take(v):
        if isinstance(v, str) and v and not v.endswith("[bot]"): L.add(v)
    for f in ["field/census/prs.jsonl", "field/census/comments.jsonl", "field/prs.jsonl", "out/prs.jsonl", "out/comments.jsonl"]:
        for line in open(os.path.join(ROOT, f)):
            r = json.loads(line)
            for k in ("author", "who", "merger", "submitted_by", "closed_by"): take(r.get(k))
    for f in ["field/census/stats.json", "out/metrics.json", "field/stats.json"]:  # top-author tables, rubric_by_login, ...
        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k in ("top5", "top_authors", "top3_declared_authors", "rubric_by_login", "operators", "authors",
                             "rubric_human_login_accounts", "rubric_under_human_login", "rubric_under_agent_login"):
                        for x in (v if isinstance(v, (list, dict)) else []):
                            take(x if isinstance(x, str) else x[0] if isinstance(x, list) and x and isinstance(x[0], str)
                                 else x.get("author") if isinstance(x, dict) else None)
                    walk(v)
            elif isinstance(o, list):
                for v in o: walk(v)
        walk(json.load(open(os.path.join(ROOT, f))))
    return {l for l in L if l not in OWN and l not in OWNERS and len(l) >= 3
            and re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", l)}  # a GitHub login, not a repo path


def pseud(l): return f"user_{h('login:' + l, 10)}"


def login_re(L):
    alts = "|".join(sorted((re.escape(l) for l in L), key=len, reverse=True))
    return re.compile(r"(?<![\w/.-])@?(" + alts + r")(?![\w/\[-])")  # "x[bot]" is a bot, kept


def scrub(o, L, pr_row=False):
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            k2 = pseud(k) if k in L else k
            if isinstance(v, str) and (k in TEXT_KEYS or (pr_row and k == "evidence")):
                out[f"{k}_sha1"] = h(v); out[f"{k}_len"] = len(v)
            else:
                out[k2] = scrub(v, L, pr_row)
        return out
    if isinstance(o, list): return [scrub(v, L, pr_row) for v in o]
    if isinstance(o, str) and o in L: return pseud(o)
    return o


def main():
    L = logins(); LRE = login_re(L)
    if os.path.exists(DIST): shutil.rmtree(DIST)
    os.makedirs(DIST)
    ign = shutil.ignore_patterns("__pycache__", ".run1.sums", "refresh.sh", "blind-packet*.md", "_leak_selftest.jsonl")
    for k in KEEP:
        src = os.path.join(ROOT, k)
        if os.path.isdir(src): shutil.copytree(src, os.path.join(DIST, k), ignore=ign)
        elif os.path.exists(src): shutil.copy2(src, os.path.join(DIST, k))
    # raw third-party pages: drop, keep seals and sample lists
    dropped = 0
    for pat in ["field/raw-census-*/*/*/*.json", "field/raw-bodies-*/*.json", "field/raw/*.json", "raw/snapshot*/*",
                "raw/pr-meta.json"]:
        for p in glob.glob(os.path.join(DIST, pat)):
            if os.path.isfile(p): os.remove(p); dropped += 1
    for d in glob.glob(os.path.join(DIST, "field/raw-census-*/*/*")) + glob.glob(os.path.join(DIST, "raw/snapshot*")):
        if os.path.isdir(d) and not os.listdir(d): os.rmdir(d)
    for f in glob.glob(os.path.join(DIST, "raw", "provenance-backfill-*.jsonl")):
        rows = [json.loads(l) for l in open(f)]
        for r in rows:
            r["evidence"] = [{"kind": e.get("kind"), "model": e.get("model"), "strong": e.get("strong"), "src": "redacted"}
                             for e in r.get("evidence", [])]
        open(f, "w").write("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    # our hand-written CI notes cite internal report paths; drop those references (metrics reads only the rules)
    ci = os.path.join(DIST, "raw", "ci-evidence.json")
    txt = re.sub(r";? ?(see|per) data/subagent-reports/[\w./-]+", "", open(ci).read())
    open(ci, "w").write(txt)
    # tables
    for p in sorted(glob.glob(os.path.join(DIST, "**", "*.json*"), recursive=True)):
        rel = os.path.relpath(p, DIST)
        pr_row = rel in ("field/census/prs.jsonl", "field/prs.jsonl", "out/prs.jsonl")
        if p.endswith(".jsonl"):
            rows = [scrub(json.loads(l), L, pr_row) for l in open(p)]
            open(p, "w").write("".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows))
        else:
            obj = scrub(json.load(open(p)), L, pr_row)
            json.dump(obj, open(p, "w"), indent=1, sort_keys=True, ensure_ascii=False)
    for p in sorted(glob.glob(os.path.join(DIST, "**", "*.md"), recursive=True)):
        s = open(p).read(); s2 = LRE.sub(lambda m: pseud(m.group(1)), s)
        if s2 != s: open(p, "w").write(s2)
    # re-seal raw/SHA256SUMS for the files that remain
    sums = os.path.join(DIST, "raw", "SHA256SUMS")
    keep = []
    for line in open(sums):
        hh, name = line.split(None, 1); name = name.strip(); pth = os.path.join(DIST, "raw", name)
        keep.append(f"{hashlib.sha256(open(pth, 'rb').read()).hexdigest()}  {name}\n" if os.path.exists(pth) else
                    f"{hh}  {name}   # original seal; file not shipped (third-party text), refetch per FETCH.md\n")
    open(sums, "w").write("".join(keep))

    # ---------- leak check ----------
    bad, warn = [], []
    for p in sorted(glob.glob(os.path.join(DIST, "**", "*"), recursive=True)):
        rel = os.path.relpath(p, DIST)
        if os.path.isdir(p) or rel == "pipeline/export_public.py": continue
        if os.path.getsize(p) > 50e6: bad.append(f"{rel}: larger than 50 MB")
        txt = open(p, errors="replace").read()
        for i, line in enumerate(txt.splitlines(), 1):
            if PRIVATE.search(line): bad.append(f"{rel}:{i}: private pattern: {line.strip()[:90]}")
        m = LRE.search(txt)
        if m:
            (warn if rel.endswith(".py") else bad).append(f"{rel}: third-party login '{m.group(1)}'")
        if rel.endswith((".json", ".jsonl")) and re.search(r'"(text|body|title|message)":\s*"', txt):
            bad.append(f"{rel}: free-text field left in table")
        if re.match(r"(field/raw|raw/snapshot)", rel) and rel.endswith(".json"): bad.append(f"{rel}: raw page shipped")
        if rel.startswith("bench/") and rel.endswith(".md") and CANARY not in txt: bad.append(f"{rel}: canary missing")
    if "canary" not in open(os.path.join(DIST, "bench/data/labels.jsonl")).readline(): bad.append("bench labels: canary missing")
    names = sum(len(re.findall(r"\bJiggy\b", open(p, errors="replace").read()))
                for p in glob.glob(os.path.join(DIST, "**", "*"), recursive=True) if os.path.isfile(p))
    with open(os.path.join(DIST, "PUBLIC-MANIFEST.txt"), "w") as f:
        for p in sorted(glob.glob(os.path.join(DIST, "**", "*"), recursive=True)):
            if os.path.isfile(p) and not p.endswith("PUBLIC-MANIFEST.txt"):
                f.write(f"{hashlib.sha256(open(p, 'rb').read()).hexdigest()}  {os.path.getsize(p):>10}  {os.path.relpath(p, DIST)}\n")
    print(f"logins pseudonymised: {len(L)}; raw files dropped: {dropped}; 'Jiggy' mentions (approved): {names}")
    for w in warn: print("NOTE (code constant, kept):", w)
    if bad:
        print("PUBLIC LEAK CHECK FAILED:\n" + "\n".join(bad[:60])); sys.exit(1)
    # the benchmark must rebuild byte-identically from the pseudonymised public tables
    import subprocess
    subprocess.run([sys.executable, "-I", os.path.join(DIST, "bench", "build.py")], check=True, stdout=subprocess.DEVNULL)
    for f in ("instances.jsonl", "labels.jsonl", "manifest.json"):
        a = hashlib.sha256(open(os.path.join(ROOT, "bench", "data", f), "rb").read()).hexdigest()
        b = hashlib.sha256(open(os.path.join(DIST, "bench", "data", f), "rb").read()).hexdigest()
        if a != b and f != "manifest.json":
            print(f"BENCH REBUILD MISMATCH in public copy: {f}"); sys.exit(1)
    print("bench rebuild from public tables: instances.jsonl and labels.jsonl identical")
    # manifest.json records the hashes of the (pseudonymised) input tables, so the public copy carries its own seal
    seal = os.path.join(DIST, "bench", "BENCH-SHA256SUMS")
    lines = []
    for line in open(seal):
        name = line.split(None, 1)[1].strip()
        if "_leak_selftest" in name: continue  # written by score.py --selftest, never shipped
        lines.append(f"{hashlib.sha256(open(os.path.join(DIST, 'bench', name), 'rb').read()).hexdigest()}  {name}\n")
    open(seal, "w").write("".join(lines))
    mf = os.path.join(DIST, "PUBLIC-MANIFEST.txt")
    with open(mf, "w") as f:
        for p in sorted(glob.glob(os.path.join(DIST, "**", "*"), recursive=True)):
            if os.path.isfile(p) and not p.endswith("PUBLIC-MANIFEST.txt") and "__pycache__" not in p:
                f.write(f"{hashlib.sha256(open(p, 'rb').read()).hexdigest()}  {os.path.getsize(p):>10}  {os.path.relpath(p, DIST)}\n")
    n = sum(len(fs) for _, _, fs in os.walk(DIST))
    print("dist-public/ ok:", n, "files")


if __name__ == "__main__":
    main()
