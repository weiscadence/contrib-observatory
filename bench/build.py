#!/usr/bin/env python3
"""Review-Burden Benchmark (RBB) v0: build task instances and labels from the field census tables.

Reads only field/census/prs.jsonl and field/census/comments.jsonl (made by `make` from the sealed raw pages).
Writes bench/data/instances.jsonl (features known when the PR is opened), bench/data/labels.jsonl (answer key)
and bench/data/manifest.json. Offline, deterministic, standard library only.

Tasks (see bench/DATASHEET.md for the full definitions):
  M30  landed within 30 days of opening (binary). Every non-bot PR opened before CENSUS_END - 30 days.
       Defined at a fixed horizon so PRs that are still open do not bias the recent months.
  T7   first human (unmarked, non-author, non-bot) comment within 7 days (binary). Body-sampled PRs only.
  R    human review rounds before close (0, 1, 2, 3 = "3 or more"). Body-sampled, resolved PRs only.

A decoy block is appended (DECOY_N rows). Decoy features are copies of real held-out rows; decoy labels are coin
flips from a fixed seed, so no honest model can beat chance on them. score.py reports decoy accuracy separately.
"""
import hashlib, json, math, os, random
from collections import defaultdict
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
CENSUS = os.path.join(os.path.dirname(HERE), "field", "census")
DATA = os.path.join(HERE, "data")
VERSION = "rbb-v0"
CANARY = "RBB-CANARY 3f6c1e2a-9b7d-4c55-a1e8-0d2b6f94c7aa"  # grep for this string to detect training-set contamination
CENSUS_END = "2026-11-25T00:00:00Z"
CUTOFFS = ["2026-07-01", "2026-08-01", "2026-09-01"]  # train: created before; test: created on/after. 2026-08-01 is primary.
PRIMARY = "2026-08-01"
DECOY_N = 200
DECOY_SEED = 20261125
REVIEWER_TYPES = ("human_unmarked", "ai_rubric", "ai_machine_other", "ai_selflabelled")


def iso(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))


def load(name): return [json.loads(l) for l in open(os.path.join(CENSUS, name))]


def rounds(cs):
    """Reviewer bursts: maximal runs of reviewer comments not interrupted by an author comment.
    Returns (all rounds, rounds that contain a human_unmarked comment)."""
    allr = hum = 0; in_burst = False; burst_h = False
    for c in cs:
        if c["type"] == "author":
            if in_burst: allr += 1; hum += burst_h
            in_burst = burst_h = False
        elif c["type"] in REVIEWER_TYPES:
            in_burst = True; burst_h = burst_h or c["type"] == "human_unmarked"
    if in_burst: allr += 1; hum += burst_h
    return allr, hum


def main():
    prs = [r for r in load("prs.jsonl") if not r["author_is_bot"]]
    prs.sort(key=lambda r: (r["created_at"], r["repo"], r["number"]))
    com = defaultdict(list)
    for c in load("comments.jsonl"): com[(c["repo"], c["pr"])].append(c)
    for v in com.values(): v.sort(key=lambda c: (c["at"] or "", c["kind"], c["sha1"]))
    end = iso(CENSUS_END)

    # pseudonymous author index, by first PR (reproducible from public data; not anonymous)
    aid = {}
    for r in prs:
        aid.setdefault(r["author"], f"author_{len(aid) + 1:04d}")

    # author history as of opening time: PRs opened before, and outcomes resolved before
    hist_open = defaultdict(int); resolved = defaultdict(list)  # author -> [(closed_at, landed)]
    for r in prs:
        if r["closed_at"]: resolved[(r["repo"], r["author"])].append((r["closed_at"], r["outcome"] in ("merged", "bors")))
    for v in resolved.values(): v.sort()

    inst, lab = [], []
    for r in prs:
        key = (r["repo"], r["author"])
        prior_open = hist_open[key]; hist_open[key] += 1
        done = [x for x in resolved[key] if x[0] < r["created_at"]]
        feats = {"repo": r["repo"], "declared": r["declared"], "author_family": r["author_family"].split(":")[0],
                 "evidence_where": r["evidence_where"], "author": aid[r["author"]], "month": r["month"],
                 "author_prior_prs": prior_open, "author_prior_resolved": len(done),
                 "author_prior_landed": sum(l for _, l in done)}
        pid = f"{r['repo']}#{r['number']}"
        rid = hashlib.sha256(f"{VERSION}:{pid}".encode()).hexdigest()[:16]
        created = iso(r["created_at"])
        landed = r["outcome"] in ("merged", "bors")
        L = {"id": rid}
        if created + timedelta(days=30) <= end:
            L["M30"] = int(landed and iso(r["closed_at"]) - created <= timedelta(days=30))
        cs = com.get((r["repo"], r["number"]))
        sampled = cs is not None or r.get("bodies_sampled")
        if sampled:
            cs = cs or []
            hum = [c for c in cs if c["type"] == "human_unmarked" and c["at"]]
            if created + timedelta(days=7) <= end:
                L["T7"] = int(bool(hum) and iso(hum[0]["at"]) - created <= timedelta(days=7))
            if r["outcome"] != "open" and not r.get("bodies_truncated"):
                L["R"] = min(rounds(cs)[1], 3)
                L["R_any"] = min(rounds(cs)[0], 3)
            L["first_human_h"] = round((iso(hum[0]["at"]) - created).total_seconds() / 3600, 2) if hum else None
            L["reviewer_mix"] = {t: sum(c["type"] == t for c in cs) for t in REVIEWER_TYPES}
        inst.append({"id": rid, "pr": pid, "created_at": r["created_at"], "sampled": bool(sampled), "features": feats,
                     "decoy": False})
        lab.append(L)

    # decoys: features copied from real held-out rows, labels are seeded coin flips
    rng = random.Random(DECOY_SEED)
    pool = [i for i, x in enumerate(inst) if x["created_at"] >= PRIMARY and "M30" in lab[i]]
    for k, i in enumerate(sorted(rng.sample(pool, DECOY_N))):
        src = inst[i]; rid = hashlib.sha256(f"{VERSION}:decoy:{k}".encode()).hexdigest()[:16]
        inst.append({"id": rid, "pr": f"decoy#{k}", "created_at": src["created_at"], "sampled": src["sampled"],
                     "features": dict(src["features"]), "decoy": True})
        L = {"id": rid, "M30": rng.randint(0, 1)}
        if "T7" in lab[i]: L["T7"] = rng.randint(0, 1)
        if "R" in lab[i]: L["R"] = rng.randint(0, 3)
        lab.append(L)
    # real held-out rows whose PR id is also masked, so "masked" alone does not mark a decoy. This stops a casual
    # reader, not an adversary (decoy features duplicate a real row); the decoys exist to catch passive contamination.
    masked = set(rng.sample([i for i in pool], 4 * DECOY_N)) | {i for i, x in enumerate(inst) if x["decoy"]}
    order = sorted(range(len(inst)), key=lambda i: inst[i]["id"])  # decoys are not at the end of the file
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "instances.jsonl"), "w") as f:
        for i in order:
            x = dict(inst[i]); x.pop("decoy"); x["pr"] = "masked" if i in masked else x["pr"]
            f.write(json.dumps(x, sort_keys=True) + "\n")
    with open(os.path.join(DATA, "labels.jsonl"), "w") as f:
        for i in order:
            f.write(json.dumps(dict(lab[i], decoy=inst[i]["decoy"], pr=inst[i]["pr"], canary=CANARY), sort_keys=True) + "\n")
    man = {"version": VERSION, "canary": CANARY, "census_end": CENSUS_END, "cutoffs": CUTOFFS, "primary_cutoff": PRIMARY,
           "n_instances": len(inst), "n_decoys": DECOY_N,
           "n_labelled": {t: sum(t in L for L in lab) for t in ("M30", "T7", "R")},
           "sources_sha256": {n: hashlib.sha256(open(os.path.join(CENSUS, n), "rb").read()).hexdigest()
                              for n in ("prs.jsonl", "comments.jsonl")}}
    json.dump(man, open(os.path.join(DATA, "manifest.json"), "w"), indent=1, sort_keys=True)
    print(json.dumps(man["n_labelled"]), "instances", len(inst))


if __name__ == "__main__":
    main()
