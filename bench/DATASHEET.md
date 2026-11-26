# Datasheet: Review-Burden Benchmark (RBB) v0

Canary: `RBB-CANARY 3f6c1e2a-9b7d-4c55-a1e8-0d2b6f94c7aa`. Benchmark data should not appear in training corpora.
If you find this string in a model's training data, the held-out labels below have leaked.

Format follows Gebru et al., "Datasheets for Datasets" (2018), shortened.

## 1. Motivation

**What question does it answer?** Pull requests (PRs) to Lean mathematics libraries now often declare that an AI
tool wrote them, and some of the review they get is machine-generated too. Maintainer review time is the scarce
resource. RBB asks: with only the information available when a PR is opened, how well can you predict how much
human review it will take and whether it lands? It also asks whether a PR's AI declaration adds anything to that
prediction once you know the repository and the author's track record.

**How it differs from MathlibPR** (arXiv 2605.07147, NeurIPS 2026 Datasets & Benchmarks track;
https://arxiv.org/abs/2605.07147). MathlibPR labels build-passing mathlib4 snapshots as merge-ready or not, and
asks a model to judge the *code*. It withholds reviewer comments and identities on purpose, has no AI-declaration
field, and covers mathlib4 only. RBB is about the *review process*: fixed-horizon landing, time to first human
review, and the number of human review rounds. It has an AI-declaration flag on every PR, types every sampled
review comment by content (human/unmarked, TauCeti rubric bot, other machine output, self-labelled AI), and covers
three repositories. RBB has no code diffs, so it cannot replace MathlibPR. The two are complementary: MathlibPR is
for judging code, RBB is for measuring review load.

**Who made it.** The contrib-observatory project (operator: Jiggy, GitHub accounts `weiscadence` and
`jiggy-cadence`, who also runs AI agents that open PRs to some of these repositories; see README, Appendix A of
REPORT.md). No funding to date.

## 2. Composition

* **Instances:** one per non-bot PR. TauCeti and formal-conjectures: every PR; mathlib4: every PR opened from
  2025-06-15, the date the `LLM-generated` label first appears. Census cut-off 2026-11-25 00:00 UTC.
  57,008 rows = 56,808 real + 200 decoys (§6).
* **Features (`instances.jsonl`, all known at opening time):** repo, declared (bool), declared tool family,
  where the declaration was found (commit trailer, body, label …), pseudonymous author id, month, and the author's
  history in that repo at opening time (PRs opened before, PRs resolved before, of which landed).
  The PR id (`owner/repo#number`) is given so that a model may fetch the PR's text and diff *as of opening*; it is
  masked on 1,000 rows (the 200 decoys and 800 real held-out rows).
* **Tasks and labels (`labels.jsonl`):**

| task | label | eligible rows | metric |
|---|---|---|---|
| M30 | landed (merged, or closed as `[Merged by Bors]`) within 30 days of opening | PRs opened by 2026-10-26 (42,443) | AUROC within repo (headline), pooled AUROC, Brier |
| T7 | first human comment (unmarked, non-author, non-bot) within 7 days | body-sampled PRs opened by 2026-11-18 (4,264) | as M30 |
| R | human review rounds before close, capped at 3 | body-sampled, resolved, not truncated (3,522) | MAE within repo (headline), MAE, exact |

  A **review round** is a maximal run of reviewer comments with no author comment in between; it is a human round
  if it contains at least one unmarked comment. Author pushes are not visible in the comment data, so rounds are
  bounded by author *comments*. `R_any` (all reviewer types) and `first_human_h` (hours) are in the key as
  descriptive fields, not tasks.
* **Why fixed horizons.** Recent PRs are more often still open. Labelling "eventually merged" among resolved PRs
  would favour fast closes in the held-out months. M30 and T7 are defined for every eligible PR, open or not.
* **Body sample.** T7 and R need comment bodies, which were fetched for a seeded sample (seed 20261125):
  TauCeti and formal-conjectures 1,000 random PRs each; mathlib4 every declared PR plus 300 random undeclared.
  So in mathlib4, declared PRs are over-represented in T7/R. Compare within repo and within declared/undeclared.
* **Splits.** Time split, three cutoffs: train = opened before the cutoff, test = opened on or after it.
  Cutoffs 2026-07-01, **2026-08-01 (primary)**, 2026-09-01. Every metric is reported at all three, and at the
  primary cutoff by repo and by declared/undeclared. TauCeti opened in June 2026, so its training data is thin at
  every cutoff (1,548 M30 rows and 28 body-sampled rows before 2026-08-01).

## 3. Collection

Read-only GitHub GraphQL API, 2026-11-25, through `field/census.py` (rate-limit aware). Raw pages are sealed by
SHA-256 (`field/raw-census-2026-11-25/SHA256SUMS`). Declaration detection is text evidence only (PR body, first five
commit messages, labels, Copilot bot author); writing style is never used. Precision about 97% on a 40-PR hand audit;
recall unmeasured. Comment typing is by content markers (`<!--tauceti-rubric:…-->` etc.), not by account.

## 4. Preprocessing

`bench/build.py` reads only the derived census tables. Bot-authored PRs are dropped. Logins are replaced by
`author_NNNN`, numbered by first PR. That is pseudonymous, not anonymous: anyone can rebuild the mapping from
public GitHub data.

## 5. Uses

Intended: measuring review load and the effect of AI declaration on it; a yardstick for triage tools that
maintainers might use; a cross-repo complement to MathlibPR. Not intended: ranking or judging individual
contributors; automatic accept/reject decisions; any claim about why declared PRs fare differently (the data is
observational and confounded by operator, area and month).

## 6. Leak checks

* The canary string is in every row of the answer key (`labels.jsonl`, field `canary`), in `manifest.json` and in
  every Markdown file of the benchmark. Grep a corpus for it.
* **Decoys.** 200 rows copy the features of real held-out rows, get a masked PR id, and have labels drawn by coin flip
  (seed 20261125). No honest model can beat chance on them. `score.py` scores decoys separately and flags a
  submission as LEAK when the one-sided binomial p-value of its decoy accuracy is below 0.001.
  `score.py --selftest` builds a submission straight from `labels.jsonl` and checks that it is flagged (it is:
  200/200 on M30), and checks that no baseline is flagged (none is).
* **Limits of the check.** It catches passive contamination (a model trained on the answer key). It does not stop
  an adversary, who can spot decoys by their duplicated features. Only 11 T7 and 9 R decoys exist, so the check has
  little power on those tasks; M30 carries it. The real labels are public on GitHub anyway. What protects the
  benchmark is the time split: a v1 refresh adds a new month of PRs opened after any model's training cut-off.

## 7. Baselines (v0, scores in LEADERBOARD.md)

prior (train base rate; train median for R), repo×declared rate, author history (landed share among the author's
already-resolved PRs, shrunk to the repo rate), and logistic/linear regression on all features. An ablation of the
regression with every declaration feature removed is in `preds/_ablation_logreg_nodecl.jsonl`. **No LLM baseline was
run in v0** (no API budget was approved). The regression for R was not tuned. It is worse than the median prior on
MAE, and it was left that way rather than tuned after looking at test scores.

## 8. Distribution and maintenance

Code MIT, derived data CC BY 4.0 (see LICENSE, LICENSE-DATA). No third-party comment text or PR body text is
included; fetch scripts recreate it from GitHub. Removal requests: open an issue on the public repository, and the
pseudonymous rows for that account will be dropped in the next refresh. Planned refresh: monthly, adding a new
held-out month.
