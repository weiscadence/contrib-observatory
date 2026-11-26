# Review-Burden Benchmark (RBB) v0

Canary: `RBB-CANARY 3f6c1e2a-9b7d-4c55-a1e8-0d2b6f94c7aa`

Predict, from what is known when a pull request is opened, how much human review it will get and whether it lands,
in three Lean mathematics repositories (TauCeti, formal-conjectures, mathlib4). Every PR carries an AI-declaration
flag. Definitions, sampling, limits and leak checks: `DATASHEET.md`. Scores: `LEADERBOARD.md`. Label rates by repo and
declaration: `DESCRIPTIVES.md`.

    make bench          # from the repo root: build instances, fit 4 baselines + 1 ablation, score, leak self-test

Submitting: write one JSON line per test row, `{"task", "cutoff", "id", "pred"}`, for every task and cutoff you
attempt (test rows = instances opened on or after the cutoff that have that task's label), then

    python3 -I bench/score.py my-preds.jsonl

Train only on rows opened before the cutoff. If you use PR text or diffs fetched from GitHub, use only what existed
at the PR's opening time; anything later (comments, labels added during review, the merge) leaks the label.
Files: `build.py` (instances, labels, decoys), `baselines.py`, `score.py`, `describe.py`, `data/`, `preds/`.
