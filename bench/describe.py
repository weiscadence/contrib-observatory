#!/usr/bin/env python3
"""Label rates by repo x declared x split for RBB v0 (writes bench/DESCRIPTIVES.md). Decoys excluded."""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build import CUTOFFS, PRIMARY, CANARY


def wilson(k, n, z=1.96):
    if not n: return "—"
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return f"{k}/{n} {100 * p:.1f}% ({100 * max(0, (c - h) / d):.1f}–{100 * min(1, (c + h) / d):.1f})"


def main():
    inst = {x["id"]: x for x in map(json.loads, open(os.path.join(HERE, "data", "instances.jsonl")))}
    lab = [x for x in map(json.loads, open(os.path.join(HERE, "data", "labels.jsonl"))) if not x["decoy"]]
    L = ["# RBB v0 descriptives", "", f"Canary: `{CANARY}`. Real rows only (decoys excluded). Wilson 95% intervals.",
         "Body-sampled tasks (T7, R) use the census comment sample: TauCeti and formal-conjectures a seeded random 1000",
         "PRs each, mathlib4 every declared PR plus a seeded random 300 undeclared PRs. Read T7/R within a repo, not pooled.", ""]
    splits = [("train <" + PRIMARY, lambda c: c < PRIMARY), ("test ≥" + PRIMARY, lambda c: c >= PRIMARY)]
    for task, what in (("M30", "landed within 30 days"), ("T7", "first human comment within 7 days"),
                       ("R", "human review rounds (3 = 3 or more), mean")):
        L += [f"## {task}: {what}", "", "| repo | declared | " + " | ".join(s for s, _ in splits) + " |", "|---|---|---|---|"]
        for repo in ("TauCetiProject/TauCeti", "google-deepmind/formal-conjectures", "leanprover-community/mathlib4"):
            for dec in (True, False):
                cells = []
                for _, f in splits:
                    ys = [l[task] for l in lab if task in l and inst[l["id"]]["features"]["repo"] == repo
                          and inst[l["id"]]["features"]["declared"] == dec and f(inst[l["id"]]["created_at"])]
                    if task == "R":
                        cells.append(f"{sum(ys) / len(ys):.2f} (n={len(ys)})" if ys else "—")
                    else:
                        cells.append(wilson(sum(ys), len(ys)))
                L.append(f"| {repo.split('/')[1]} | {'yes' if dec else 'no'} | " + " | ".join(cells) + " |")
        L.append("")
    L += ["## Reviewer mix on body-sampled PRs (all splits)", "", "| repo | human_unmarked | ai_rubric | ai_machine_other | ai_selflabelled |",
          "|---|---|---|---|---|"]
    for repo in ("TauCetiProject/TauCeti", "google-deepmind/formal-conjectures", "leanprover-community/mathlib4"):
        tot = {}
        for l in lab:
            if "reviewer_mix" in l and inst[l["id"]]["features"]["repo"] == repo:
                for k, v in l["reviewer_mix"].items(): tot[k] = tot.get(k, 0) + v
        n = sum(tot.values())
        L.append(f"| {repo.split('/')[1]} | " + " | ".join(wilson(tot.get(k, 0), n) for k in
                 ("human_unmarked", "ai_rubric", "ai_machine_other", "ai_selflabelled")) + " |")
    open(os.path.join(HERE, "DESCRIPTIVES.md"), "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
