#!/usr/bin/env python3
"""RBB v0 baselines. Writes bench/preds/<baseline>.jsonl with one row per (task, cutoff, id) in each test split.

Each baseline is fit on train rows only (created before the cutoff, labels from labels.jsonl) and predicts every
test row (created on/after the cutoff), decoys included: decoys look like ordinary test rows to a model.
  prior         train base rate (binary tasks) or train mean (R)
  repo_decl     train rate per (repo, declared), shrunk to the prior with weight 20
  author_hist   the author's own landed share among PRs resolved before this PR opened, shrunk to the repo rate
                with weight 5 (uses only information public at opening time); for T7 and R, the train mean per author
  logreg        logistic regression (binary) / linear regression (R) on one-hot repo, declared, family, evidence
                location and log author history counts; plain batch gradient descent, fixed iterations, no tuning
                on test. Fit on a seeded 10,000-row subsample of train when train is larger.
"""
import json, math, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build import CUTOFFS

TASKS = ("M30", "T7", "R")


def load():
    inst = {x["id"]: x for x in map(json.loads, open(os.path.join(HERE, "data", "instances.jsonl")))}
    lab = {x["id"]: x for x in map(json.loads, open(os.path.join(HERE, "data", "labels.jsonl")))}
    return inst, lab


def split(inst, lab, task, cut):
    tr = [(inst[i], lab[i][task]) for i in sorted(inst) if task in lab[i] and inst[i]["created_at"] < cut and not lab[i]["decoy"]]
    te = [inst[i] for i in sorted(inst) if task in lab[i] and inst[i]["created_at"] >= cut]
    return tr, te


def mean(ys, default=0.5): return sum(ys) / len(ys) if ys else default


def prior(tr, te, task):
    ys = sorted(y for _, y in tr)
    m = ys[len(ys) // 2] if task == "R" else mean(ys)  # R is scored by MAE, so the median is the right constant
    return {x["id"]: m for x in te}


def repo_decl(tr, te, task, w=20):
    m = mean([y for _, y in tr]); g = defaultdict(list)
    for x, y in tr: g[(x["features"]["repo"], x["features"]["declared"])].append(y)
    est = {k: (sum(v) + w * m) / (len(v) + w) for k, v in g.items()}
    return {x["id"]: est.get((x["features"]["repo"], x["features"]["declared"]), m) for x in te}


def author_hist(tr, te, task, w=5):
    m = mean([y for _, y in tr]); rg = defaultdict(list); ag = defaultdict(list)
    for x, y in tr:
        rg[x["features"]["repo"]].append(y); ag[(x["features"]["repo"], x["features"]["author"])].append(y)
    rm = {k: mean(v, m) for k, v in rg.items()}
    out = {}
    for x in te:
        f = x["features"]; base = rm.get(f["repo"], m)
        if task == "M30":  # opening-time history: landed share among the author's already-resolved PRs
            out[x["id"]] = (f["author_prior_landed"] + w * base) / (f["author_prior_resolved"] + w)
        else:
            v = ag.get((f["repo"], f["author"]), [])
            out[x["id"]] = (sum(v) + w * base) / (len(v) + w)
    return out


def vec(f, vocab, nodecl=False):
    if nodecl:  # ablation: drop every declaration-derived feature
        f = dict(f, declared=False, author_family="", evidence_where="")
    v = [1.0]
    for k in ("repo", "author_family", "evidence_where"):
        v += [1.0 if f[k] == c else 0.0 for c in vocab[k]]
    v += [1.0 if f["declared"] else 0.0, math.log1p(f["author_prior_prs"]) / 5, math.log1p(f["author_prior_resolved"]) / 5,
          (f["author_prior_landed"] + 1) / (f["author_prior_resolved"] + 2)]
    return v


def logreg(tr, te, task, iters=150, lr=0.5, cap=10000, nodecl=False):
    if len(tr) > cap:  # pure-Python gradient descent; a seeded subsample keeps the fit under a minute
        import random; tr = random.Random(f"{task}:{len(tr)}").sample(tr, cap)
    tr = [(dict(x, features=dict(x["features"])), y) for x, y in tr]
    vocab = {k: sorted({str(x["features"][k]) for x, _ in tr}) for k in ("repo", "author_family", "evidence_where")}
    for x, _ in tr:
        for k in vocab: x["features"][k] = str(x["features"][k])
    X = [vec(x["features"], vocab, nodecl) for x, _ in tr]; Y = [y for _, y in tr]
    binary = task != "R"; d = len(X[0]); wt = [0.0] * d; n = len(X)
    for _ in range(iters):
        g = [0.0] * d
        for xi, yi in zip(X, Y):
            z = sum(a * b for a, b in zip(wt, xi))
            p = 1 / (1 + math.exp(-max(-30, min(30, z)))) if binary else z
            e = p - yi
            for j in range(d): g[j] += e * xi[j]
        wt = [a - lr * b / n - 1e-4 * a for a, b in zip(wt, g)]
    out = {}
    for x in te:
        f = dict(x["features"]); f.update({k: str(f[k]) for k in vocab})
        z = sum(a * b for a, b in zip(wt, vec(f, vocab, nodecl)))
        out[x["id"]] = 1 / (1 + math.exp(-max(-30, min(30, z)))) if binary else min(3.0, max(0.0, z))
    return out


BASELINES = {"prior": prior, "repo_decl": repo_decl, "author_hist": author_hist, "logreg": logreg,
             # ablation, not a leaderboard entry: logreg with the declaration features removed
             "_ablation_logreg_nodecl": lambda tr, te, task: logreg(tr, te, task, nodecl=True)}


def main():
    inst, lab = load()
    os.makedirs(os.path.join(HERE, "preds"), exist_ok=True)
    for name, fn in BASELINES.items():
        rows = []
        for task in TASKS:
            for cut in CUTOFFS:
                tr, te = split(inst, lab, task, cut)
                if not tr: continue
                for i, p in sorted(fn(tr, te, task).items()):
                    rows.append({"task": task, "cutoff": cut, "id": i, "pred": round(p, 6)})
        with open(os.path.join(HERE, "preds", f"{name}.jsonl"), "w") as f:
            for r in rows: f.write(json.dumps(r, sort_keys=True) + "\n")
        print(name, len(rows))


if __name__ == "__main__":
    main()
