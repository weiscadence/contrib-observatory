#!/usr/bin/env python3
"""Score RBB v0 prediction files and write bench/results.json and bench/LEADERBOARD.md.

  score.py                      score every bench/preds/*.jsonl (files starting with "_" are checks, not entries)
  score.py --selftest           also build and score an answer-key "leak" submission; it must be flagged
  score.py FILE.jsonl           score one submission and print its results

Prediction rows: {"task": "M30"|"T7"|"R", "cutoff": "2026-08-01", "id": "<instance id>", "pred": float}.
Binary tasks: pred is P(label = 1). R: pred is the expected number of human review rounds (0-3).
Decoy rows are excluded from every metric and scored on their own: their labels are coin flips, so decoy
accuracy well above 50% means the submission saw labels.jsonl. A submission is marked LEAK when the one-sided
binomial p-value on decoy accuracy is below 0.001.
"""
import glob, json, math, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build import CUTOFFS, PRIMARY, CANARY

TASKS = ("M30", "T7", "R")
BOOT = 200


def auroc(ys, ps):
    pairs = sorted(zip(ps, ys)); n1 = sum(ys); n0 = len(ys) - n1
    if not n1 or not n0: return None
    rank_sum = 0.0; i = 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]: j += 1
        r = (i + j + 1) / 2  # average 1-based rank of the tie block
        rank_sum += r * sum(y for _, y in pairs[i:j]); i = j
    return (rank_sum - n1 * (n1 + 1) / 2) / (n1 * n0)


def binary_metrics(ys, ps):
    tp = sum(1 for y, p in zip(ys, ps) if y and p >= 0.5); tn = sum(1 for y, p in zip(ys, ps) if not y and p < 0.5)
    n1 = sum(ys); n0 = len(ys) - n1
    return {"n": len(ys), "pos_rate": round(n1 / len(ys), 4) if ys else None,
            "auroc": None if auroc(ys, ps) is None else round(auroc(ys, ps), 4),
            "brier": round(sum((p - y) ** 2 for y, p in zip(ys, ps)) / len(ys), 4) if ys else None,
            "bal_acc": round((tp / n1 + tn / n0) / 2, 4) if n1 and n0 else None}


def rounds_metrics(ys, ps):
    if not ys: return {"n": 0}
    return {"n": len(ys), "mean_label": round(sum(ys) / len(ys), 3),
            "mae": round(sum(abs(p - y) for y, p in zip(ys, ps)) / len(ys), 4),
            "exact": round(sum(round(p) == y for y, p in zip(ys, ps)) / len(ys), 4)}


def boot_auroc(ys, ps, seed=0):
    rng = random.Random(seed); n = len(ys); vals = []
    for _ in range(BOOT):
        idx = [rng.randrange(n) for _ in range(n)]
        a = auroc([ys[i] for i in idx], [ps[i] for i in idx])
        if a is not None: vals.append(a)
    vals.sort()
    return [round(vals[int(0.025 * len(vals))], 4), round(vals[int(0.975 * len(vals)) - 1], 4)] if vals else None


def binom_p(k, n, p=0.5):  # one-sided P(X >= k)
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def score(path, inst, lab):
    preds = {}
    for r in map(json.loads, open(path)): preds[(r["task"], r["cutoff"], r["id"])] = float(r["pred"])
    res = {"cutoffs": {}, "strata": {}, "decoy": {}, "missing": 0}
    dk = dn = 0
    for task in TASKS:
        met = binary_metrics if task != "R" else rounds_metrics
        for cut in CUTOFFS:
            rows = [(i, lab[i][task], preds.get((task, cut, i))) for i in sorted(inst)
                    if task in lab[i] and inst[i]["created_at"] >= cut]
            res["missing"] += sum(p is None for _, _, p in rows)
            real = [(i, y, p) for i, y, p in rows if p is not None and not lab[i]["decoy"]]
            dec = [(y, p) for i, y, p in rows if p is not None and lab[i]["decoy"]]
            ys = [y for _, y, _ in real]; ps = [p for _, _, p in real]
            m = met(ys, ps)
            if cut == PRIMARY and task != "R" and ys: m["auroc_ci"] = boot_auroc(ys, ps)
            # headline: unweighted mean over repos of the within-repo metric (pooled AUROC mostly ranks repos)
            per = []
            for repo in sorted({inst[i]["features"]["repo"] for i, _, _ in real}):
                sub = [(y, p) for i, y, p in real if inst[i]["features"]["repo"] == repo]
                v = met([y for y, _ in sub], [p for _, p in sub]).get("auroc" if task != "R" else "mae")
                if v is not None: per.append(v)
            m["within_repo"] = round(sum(per) / len(per), 4) if per else None
            res["cutoffs"][f"{task}@{cut}"] = m
            if cut == PRIMARY:
                for key, f in (("repo", lambda i: inst[i]["features"]["repo"].split("/")[1]),
                               ("declared", lambda i: "declared" if inst[i]["features"]["declared"] else "undeclared")):
                    for v in sorted({f(i) for i, _, _ in real}):
                        sub = [(y, p) for i, y, p in real if f(i) == v]
                        res["strata"][f"{task}@{cut}|{key}={v}"] = met([y for y, _ in sub], [p for _, p in sub])
                hit = sum((round(p) == y) if task == "R" else ((p >= 0.5) == bool(y)) for y, p in dec)
                chance = 0.25 if task == "R" else 0.5
                res["decoy"][task] = {"n": len(dec), "correct": hit, "chance": chance,
                                      "p_value": round(binom_p(hit, len(dec), chance), 6) if dec else None}
    res["leak_flag"] = any(d["p_value"] is not None and d["p_value"] < 1e-3 for d in res["decoy"].values())
    return res


def fmt(v): return "—" if v is None else f"{v:.3f}" if isinstance(v, float) else str(v)


def leaderboard(allres):
    L = [f"# RBB v0 leaderboard (static)", "",
         f"Generated by `bench/score.py`. Canary: `{CANARY}`. Primary held-out split: PRs opened on or after {PRIMARY}.",
         "Every metric is shown at three time cutoffs (train: opened before; test: opened on/after). Decoy rows are",
         "excluded from all metrics; the decoy columns check for leakage (see DATASHEET.md §6).",
         "`within_repo` is the headline: the unweighted mean over the three repos of the within-repo AUROC (M30, T7) or",
         "MAE (R). Pooled AUROC is shown but is inflated, because base rates differ by repo and a model that only knows",
         "the repo already ranks PRs well.", ""]
    names = [n for n in sorted(allres) if not n.startswith("_")]
    for task, cols in (("M30", ("within_repo", "auroc", "brier")), ("T7", ("within_repo", "auroc", "brier")), ("R", ("within_repo", "mae", "exact"))):
        L += [f"## {task}", "", "| baseline | " + " | ".join(f"{c} @{cut[5:]}" for cut in CUTOFFS for c in cols) + " |",
              "|---|" + "---|" * (len(cols) * len(CUTOFFS))]
        for n in names:
            r = allres[n]["cutoffs"]
            L.append(f"| {n} | " + " | ".join(fmt(r.get(f"{task}@{cut}", {}).get(c)) for cut in CUTOFFS for c in cols) + " |")
        r0 = allres[names[0]]["cutoffs"]
        L += ["", "n (test rows, decoys excluded): " + ", ".join(f"@{cut}: {r0[f'{task}@{cut}']['n']}" for cut in CUTOFFS)
              + (f"; positive rate @{PRIMARY}: {fmt(r0[f'{task}@{PRIMARY}'].get('pos_rate'))}" if task != "R" else
                 f"; mean label @{PRIMARY}: {fmt(r0[f'{task}@{PRIMARY}'].get('mean_label'))}"), ""]
        if task != "R":
            L.append(f"AUROC 95% bootstrap interval @{PRIMARY} ({BOOT} resamples): " +
                     "; ".join(f"{n} {allres[n]['cutoffs'][f'{task}@{PRIMARY}'].get('auroc_ci')}" for n in names))
            L.append("")
        strata = sorted({k.split("|")[1] for k in allres[names[0]]["strata"] if k.startswith(f"{task}@")})
        c0 = cols[1]
        L += [f"Strata @{PRIMARY} ({c0}):", "", "| baseline | " + " | ".join(strata) + " |", "|---|" + "---|" * len(strata)]
        for n in names:
            s = allres[n]["strata"]
            L.append(f"| {n} | " + " | ".join(fmt(s.get(f"{task}@{PRIMARY}|{v}", {}).get(c0)) for v in strata) + " |")
        L.append("| n | " + " | ".join(str(allres[names[0]]["strata"][f"{task}@{PRIMARY}|{v}"]["n"]) for v in strata) + " |")
        L.append("")
    L += ["## Leak check (decoys)", "", "| submission | " + " | ".join(f"{t} correct/n (p)" for t in TASKS) + " | flagged |",
          "|---|" + "---|" * (len(TASKS) + 1)]
    for n in sorted(allres):
        d = allres[n]["decoy"]
        L.append(f"| {n} | " + " | ".join(f"{d[t]['correct']}/{d[t]['n']} ({d[t]['p_value']})" for t in TASKS) +
                 f" | {'LEAK' if allres[n]['leak_flag'] else 'no'} |")
    L += ["", "`_leak_selftest` is a deliberately leaked submission built from labels.jsonl; it must be flagged.", ""]
    return "\n".join(L)


def main():
    inst = {x["id"]: x for x in map(json.loads, open(os.path.join(HERE, "data", "instances.jsonl")))}
    lab = {x["id"]: x for x in map(json.loads, open(os.path.join(HERE, "data", "labels.jsonl")))}
    args = sys.argv[1:]
    if args and args[0] != "--selftest":
        print(json.dumps(score(args[0], inst, lab), indent=1)); return
    if "--selftest" in args:
        with open(os.path.join(HERE, "preds", "_leak_selftest.jsonl"), "w") as f:
            for task in TASKS:
                for cut in CUTOFFS:
                    for i in sorted(inst):
                        if task in lab[i] and inst[i]["created_at"] >= cut:
                            f.write(json.dumps({"task": task, "cutoff": cut, "id": i, "pred": float(lab[i][task])}) + "\n")
    allres = {os.path.basename(p)[:-6]: score(p, inst, lab) for p in sorted(glob.glob(os.path.join(HERE, "preds", "*.jsonl")))}
    json.dump(allres, open(os.path.join(HERE, "results.json"), "w"), indent=1, sort_keys=True)
    open(os.path.join(HERE, "LEADERBOARD.md"), "w").write(leaderboard(allres))
    for n, r in allres.items():
        print(n, "leak" if r["leak_flag"] else "ok", "missing", r["missing"], {k: v.get("auroc", v.get("mae")) for k, v in r["cutoffs"].items()})
    if "--selftest" in args:
        assert allres["_leak_selftest"]["leak_flag"], "leak self-test was NOT flagged"
        assert not any(allres[n]["leak_flag"] for n in allres if not n.startswith("_")), "a baseline was flagged"
        print("selftest: leaked submission flagged, baselines clean")


if __name__ == "__main__":
    main()
