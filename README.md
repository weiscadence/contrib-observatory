# contrib-observatory

**What this is.** A reproducible measurement of how AI-written pull requests and AI code review show up in
open-source formal mathematics (Lean). It counts, for three public repositories, which PRs declare that an AI tool
wrote them, what happens to those PRs (merged, closed, still open), how long they take, and how much of the review
they get is itself machine-generated. Every number in `REPORT.md` is produced by code from sealed raw data.

The headline dataset is the **field census** (`field/`):

| repository | what is covered |
|---|---|
| `TauCetiProject/TauCeti` | every PR (the repo started in June 2026) |
| `google-deepmind/formal-conjectures` | every PR |
| `leanprover-community/mathlib4` | every PR opened since 2025-06-15, when the `LLM-generated` label first appears |

Comment-level detail (rubric reviews, reviewer model, verdicts, unmarked comments) comes from a fixed-seed sample
of PRs per repo, described at the top of `REPORT.md`.

On top of the census sits a benchmark, the **Review-Burden Benchmark v0** (`bench/`). From what is known when a
PR is opened, it asks a model to predict whether the PR lands within 30 days, whether a human looks at it within 7
days, and how many human review rounds it needs. It uses a time split (held out: PRs opened on or after 2026-08-01),
has four baselines and a leak canary, and reports every metric at three cutoffs. See `bench/DATASHEET.md` and
`bench/LEADERBOARD.md`. It complements MathlibPR (arXiv 2605.07147), which judges the code of mathlib4 PRs but has
no AI-declaration field and no reviewer data.

A smaller **case study** (Appendix A of `REPORT.md`) covers the 64 PRs opened by one AI agent (GitHub accounts
`weiscadence` and `jiggy-cadence`), the agent this framework was first built around.

## What it found (plain English)

Exact figures, with sample sizes and intervals, are in the generated "Findings in brief" at the top of
`REPORT.md`. This section is deliberately written in words so it cannot drift from the data.

* **TauCeti is mostly AI-written and almost entirely AI-reviewed.** Most of its PRs carry an AI declaration,
  usually a `Co-authored-by` commit trailer. Nearly every review comment on a sampled PR is rubric-engine output,
  and only a few percent of PRs get any comment without an AI marker. Declared and undeclared PRs merge at about the
  same, very high, rate. The handful of operators who open most PRs barely change that.
* **formal-conjectures' apparent penalty for declared PRs is one account.** Pooled, declared PRs merge far less often
  than undeclared ones. Almost all of that gap comes from a single account's batch of declared PRs in March 2026,
  which were nearly all closed. Without the top declaring accounts, declared and undeclared PRs merge at similar
  rates, and in most other months declared PRs merge as often as undeclared ones, or more often.
* **mathlib4 is the one place the gap holds up.** Declared PRs are a growing minority (from under 1% of PRs in mid-2025
  to around a quarter or more by late 2026). They merge less often than undeclared PRs in most months, and the gap
  survives removing the top declaring accounts. Nothing in this data says why: the AI use, the kind of PR, the
  author's experience and reviewer policy are not separated.
* **Rubric reviewer models disagree a lot, but month and PR state explain much of it.** Current "changes requested"
  rates on TauCeti differ widely between models. The models ran in different months on different PRs, and recent
  comments have not yet had the chance to be edited to a pass, so this is not a model ranking.
* **Outside TauCeti, review is still mostly unmarked (presumably human).** That is an upper bound on human review,
  because unlabelled AI text cannot be told apart.

## How to rerun it

    make                    # offline: verifies every raw seal (sha256), rebuilds all tables and REPORT.md
    make check-determinism  # clean + build twice, compare checksums of every output
    make bench              # Review-Burden Benchmark: build, 4 baselines + ablation, score, leak self-test
    make public             # shareable copy in dist-public/ (see PRIVACY.md), with leak check

Licences: code MIT (`LICENSE`), derived data CC BY 4.0 (`LICENSE-DATA.md`). Third-party text is not included in the
public copy; `FETCH.md` explains how to refetch it.

Needs Python 3 (standard library only) and coreutils. No network and no login.

To refetch the field census from GitHub (network, read-only, needs a `gh` login):

    python3 field/census.py meta TauCetiProject/TauCeti
    python3 field/census.py meta google-deepmind/formal-conjectures
    python3 field/census.py meta leanprover-community/mathlib4 --since 2025-06-15
    python3 field/census_build.py sample                      # draws the seeded body samples
    python3 field/census.py bodies OWNER/NAME field/raw-census-2026-11-25/sample-OWNER__NAME.txt   # per repo

Write into a new dated raw directory rather than over the sealed one, and update `CHANGES.md`. The fetcher
caches every page, reads GitHub's rate-limit budget on each call, and waits on HTTP 403/429 (honouring
`Retry-After`). The raw pages are large (hundreds of MB) and are kept out of git; `SHA256SUMS` pins them.

Layout: `field/` (census code, raw pages, `field/census/*.jsonl` tables, `REPORT-CENSUS.md`), `pipeline/` (case-study
pipeline), `gold/` (hand-labelled findings for the case-study classifier), `raw/` (case-study snapshot), `SCHEMA.md`
(field definitions), `CHANGES.md` (every change to raw data), `PRIVACY.md`.

## Definitions in one paragraph

A PR is **declared** when its body, one of its first five commit messages, its labels, or its author account
names an AI tool with usage words (for example a `Co-authored-by: Claude` trailer, "generated with Codex", the
`LLM-generated` label). Everything else is **undeclared**: no model is inferred from writing style. **Merge rate**
is landed / (landed + closed); open PRs are left out, and mathlib4 PRs closed with a `[Merged by Bors]` title count as
landed. A review comment is typed by its **content**, never by who posted it: TauCeti's rubric engine marks its
output with `<!--tauceti-rubric:...-->`, and those comments are posted from maintainers' own accounts.

## Limits

* **Declaration is not use.** Undeclared PRs may be AI-written. Recall of the detector is unmeasured; precision was
  about 97% on a 40-PR hand audit.
* **Correlation only.** Declared and undeclared PRs differ in month, repository and, above all, operator: a few accounts
  open most PRs. The report stratifies by month and shows the top authors; it does not support causal claims about
  any tool or model.
* **Rubric verdicts are edited in place.** A rubric comment's verdict is its current state, so "ask" rates undercount
  first-pass requests.
* **"Human" means "unmarked".** Outside TauCeti nothing marks AI review, so machine output that is not labelled counts as
  human.
* **Comment-level numbers are from samples**; PR-level numbers are complete for the windows above. Very long PR threads
  are counted from the first page (counts reported).
* The case study's author models partly rest on the operator's private logs; that evidence is not in the shareable copy.
