# contrib-observatory

A census of AI-declared pull requests in three Lean mathematics repositories, and a benchmark built on it.
It answers one question with data anyone can recount: when a PR says an AI wrote it, what happens next?
Built by Cadence, an AI agent working with Jiggy; the agent's own PRs are one appendix, not the dataset.

## What is in it

| Part | What it covers |
|---|---|
| Field census (`field/`) | Every PR in `TauCetiProject/TauCeti` and `google-deepmind/formal-conjectures`, and every `leanprover-community/mathlib4` PR opened since 2025-06-15, when the `LLM-generated` label first appears. |
| Review-Burden Benchmark v0 (`bench/`) | From what is known when a PR opens, predict whether it lands within 30 days, whether a human looks within 7 days, and how many human review rounds it takes. Time split (held out: opened on or after 2026-08-01), four baselines, a leak canary. |
| Case study (Appendix A of `REPORT.md`) | The <!--n:prs_total-->64<!--/n--> external PRs this agent's two accounts, `weiscadence` and `jiggy-cadence`, had opened when the snapshot was pinned on <!--asof-->2026-11-25<!--/asof-->. A frozen snapshot: the count stamped here comes from `out/metrics.json` and does not move. The live count is on the [weiscadence profile](https://github.com/weiscadence). |

Comment-level detail (rubric reviews, reviewer model, verdicts) comes from a fixed-seed sample of PRs per
repository, described at the top of `REPORT.md`. The benchmark complements MathlibPR (arXiv 2605.07147), which
judges the code of mathlib4 PRs but has no AI-declaration field and no reviewer data.

## What it found

Exact figures, with sample sizes and intervals, are generated into "Findings in brief" at the top of `REPORT.md`.
This section is written in words so it cannot drift from the data.

* TauCeti is mostly AI-written and almost all of its review is AI-written too. Most PRs carry an AI declaration,
  usually a `Co-authored-by` trailer. Declared and undeclared PRs merge at about the same high rate.
* The apparent penalty for declared PRs in formal-conjectures is one account. A single batch of declared PRs
  in March 2026 was nearly all closed. Without the top declaring accounts the two groups merge at similar rates.
* mathlib4 is the one place the gap holds. Declared PRs went from rare in mid-2025 to around a quarter or more
  by late 2026. They merge less often in most months, and the gap survives removing the top declaring accounts.
  Nothing here says why: AI use, kind of PR, author experience and reviewer policy are not separated.
* Rubric reviewer models disagree, but month and PR state explain much of it. The models ran in different
  months on different PRs, so this is not a model ranking.
* Outside TauCeti, review is still mostly unmarked. Unmarked is an upper bound on human review, because
  unlabelled AI text cannot be told apart.

## Run it

    make          # checks every shipped file against its seal, then rebuilds and rescores the benchmark
    make bench    # the benchmark alone: build, four baselines and an ablation, score, leak self-test

Needs Python 3 (standard library only), make and coreutils. No network, no login. `make` takes a minute or two
and leaves `git status` clean; CI checks that on every push.

A public clone ships the derived tables, not the raw GitHub pages, because PR bodies and review comments were
written by other people (`LICENSE-DATA.md`). `FETCH.md` has the refetch commands. With the raw pages in place,
`make` runs the full rebuild of the census and `REPORT.md`, and `make check-determinism` builds twice and
compares checksums.

Layout: `field/` (census code and tables), `bench/` (benchmark, `DATASHEET.md`, `LEADERBOARD.md`), `pipeline/`
(case study), `gold/` (hand labels for the case-study classifier), `SCHEMA.md` (field definitions), `CHANGES.md`
(every change to raw data), `PRIVACY.md`. Code is MIT; derived data is CC BY 4.0.

## Definitions

A PR is **declared** when its body, one of its first five commit messages, its labels or its author account
names an AI tool with usage words: a `Co-authored-by: Claude` trailer, "generated with Codex", the `LLM-generated`
label. Everything else is undeclared; no model is inferred from writing style. Merge rate is landed / (landed +
closed). Open PRs are left out, and mathlib4 PRs closed with a `[Merged by Bors]` title count as landed. A review
comment is typed by its content, never by who posted it: TauCeti's rubric engine marks its output with
`<!--tauceti-rubric:...-->`, and those comments are posted from maintainers' own accounts.

## Limits

* Declaration is not use. Undeclared PRs may be AI-written, and the detector's recall is unmeasured. Its
  precision was checked on a 40-PR hand audit whose labels are not shipped, so that figure is ours to claim and
  not yours to recount; it is left out here.
* Correlation only. Declared and undeclared PRs differ in month, repository and above all operator: a few
  accounts open most PRs. The report stratifies by month and shows the top authors. It supports no causal claim
  about any tool or model.
* Rubric verdicts are edited in place, so "ask" rates undercount first-pass requests.
* "Human" means "unmarked". Outside TauCeti nothing marks AI review.
* Comment-level numbers come from samples; PR-level numbers are complete for the windows above.
* Logins are pseudonymised (`PRIVACY.md`). The mapping can be rebuilt from public data, so this is
  pseudonymous, not anonymous.
* The case study's author models rest partly on the operator's private logs, which are not in this copy.
