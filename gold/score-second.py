#!/usr/bin/env python3
"""Score a second labeller against our gold set.
Usage: score-second.py LABELS.csv [--classified out/findings.classified.jsonl]
LABELS.csv: `id,label` lines (blank lines, `#` comments and an `id,label` header are ignored).
Reports: coverage, raw agreement and Cohen's kappa (rater 2 vs gold rater 1); classifier (kw-v1)
agreement + kappa vs rater 1, vs rater 2, and vs the consensus (items where both raters agree).
Unknown labels are reported and kept (they count as disagreement).
"""
import collections, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def kappa(pairs):
    n = len(pairs)
    if not n: return None
    po = sum(a == b for a, b in pairs) / n
    ca, cb = collections.Counter(a for a, _ in pairs), collections.Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def line(name, pairs):
    n = len(pairs); a = sum(x == y for x, y in pairs); k = kappa(pairs)
    return f"{name:34s} n={n:3d}  agree={a:3d} ({100 * a / n if n else 0:5.1f}%)  kappa={'n/a' if k is None else f'{k:.3f}'}"


def main(argv):
    if not argv: sys.exit(__doc__)
    cl = argv[argv.index("--classified") + 1] if "--classified" in argv else f"{ROOT}/out/findings.classified.jsonl"
    gold = {g["id"]: g["label"] for g in (json.loads(l) for l in open(f"{ROOT}/gold/gold-40.jsonl"))}
    clf = {f["id"]: f["class"] for f in (json.loads(l) for l in open(cl))}
    r2, bad = {}, []
    for raw in open(argv[0]):
        s = raw.strip()
        if not s or s.startswith("#") or s.lower().replace(" ", "") == "id,label": continue
        i, _, lab = s.partition(","); i, lab = i.strip().strip("`"), lab.strip().strip("`").lower()
        if i not in gold: bad.append(f"unknown id {i}"); continue
        if i in r2 and r2[i] != lab: bad.append(f"duplicate id {i} with different labels")
        r2[i] = lab
    allowed = set(gold.values()) | set(clf.values()) | {"policy", "non-actionable", "correctness", "root-cause", "tests", "ci",
              "attribution", "scope", "reuse", "docs", "placement", "proof-quality", "naming", "generality", "api-design", "other"}
    bad += [f"label not in taxonomy: {i},{l}" for i, l in sorted(r2.items()) if l not in allowed]
    ids = sorted(set(gold) & set(r2))
    print(f"rater-2 labels: {len(r2)} / {len(gold)} gold items" + (f"; missing {len(gold) - len(ids)}" if len(ids) < len(gold) else ""))
    for b in bad: print("  warn:", b)
    print(line("rater2 vs rater1 (gold)", [(gold[i], r2[i]) for i in ids]))
    print(line("classifier vs rater1", [(gold[i], clf[i]) for i in sorted(gold) if i in clf]))
    print(line("classifier vs rater2", [(r2[i], clf[i]) for i in ids if i in clf]))
    cons = [i for i in ids if gold[i] == r2[i]]
    print(line("classifier vs consensus (r1==r2)", [(gold[i], clf[i]) for i in cons if i in clf]))
    dis = [(i, gold[i], r2[i]) for i in ids if gold[i] != r2[i]]
    if dis:
        print("rater disagreements (id: rater1 -> rater2):")
        for i, a, b in dis: print(f"  {i}: {a} -> {b}")
        print("disagreement pairs:", ", ".join(f"{k} x{v}" for k, v in collections.Counter(f"{a}/{b}" for _, a, b in dis).most_common()))


if __name__ == "__main__":
    main(sys.argv[1:])
