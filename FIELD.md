# FIELD: how our numbers sit against the literature (generated from FIELD.in.md)

Our numbers are stamped from `out/metrics.json`. Literature numbers are quoted from
a literature survey made for this project (each number with its arXiv id). The
landscape report fetched only some of the papers in full; it marks the others "abstract only",
and that caveat carries over to this file.

## Merge rate
* Ours: <!--n:prs_landed/(prs_landed+prs_closed)%-->71%<!--/n--> of resolved PRs (95% CI
  <!--n:merge_rate_lo-->58<!--/n-->–<!--n:merge_rate_hi-->82<!--/n--> %), n =
  <!--n:prs_landed+prs_closed-->49<!--/n-->.
* AIDev-pop (Ehsani et al., arXiv 2601.15195): 71.48% over 33,596 agent PRs in repos with >100
  stars; Claude Code 59.04% (n = 459). Task type matters more than agent (Pinna et al.,
  2602.08915: docs 82.1% vs features 66.1%).
* **Comparable:** the same definition (landed over closed + merged), PR-level unit.
  **Not comparable:** their repos are mostly general software and ours are mostly formal math.
  They pool many operators and we have one. They count GitHub merges, while we also count Bors
  landings. Our interval spans the whole range the studies report, so we cannot claim to be
  above or below the field.

## Rejection / failure reasons
| literature class (source) | our class | where we match |
|---|---|---|
| duplicate / ignores existing code ("More Code, Less Reuse", 2601.21276; 23% duplicate PRs in 2601.15195; 6.5% of comments name an out-of-diff item, 2610.15567) | reuse | among our top classes (REPORT §5); ⛔ reuse blocks preceded the closure of TauCeti#8953 and #8954 |
| CI / test failure (17% of rejections; strongest predictor, 2601.15195) | ci, tests | rare for us: Lean repos gate on CI before review, so CI failures do not reach reviewers |
| unwanted feature / scope (4%) | scope | present; TauCeti rubric `scope` and off-roadmap blocks |
| docs gaps (#2 theme after correctness, 2601.19287) | docs | the largest class by asks in this snapshot (REPORT §5); in TauCeti it includes PR-description Q-blocks |
| reviewer abandonment (38%, top reason) | (not measured) | not observable from our harvest: open PRs with no comments are `none`, not "abandoned" |
| over-general / over-specialised API | generality, api-design | **no literature analogue found**; it is specific to math libraries and is our contribution to the taxonomy |

## Review regime
* The literature finds that most agent PRs receive no review and that agents do most of the
  reviewing (Przymus et al., 2605.02273). Ours agrees: only <!--n:comments_human/comments_total%-->10%<!--/n-->
  of comments carry no AI marker, and TauCeti review is by AI rubric by design.
* Verified subset: <!--n:verified-->4<!--/n--> PRs landed in Lean with a human sign-off. We know
  of no study that reports an analogous "type-checked + human-signed" subset, so this number
  has no comparator.

## Repo AI-policy context (from ai-pr-landscape.md §2)
| repo in our data | stance | consequence for comparability |
|---|---|---|
| TauCeti | AI-authored by design, AI-reviewed | outcomes measure rubric fit; not comparable to human-reviewed repos |
| TauCetiRoadmap | human-controlled, AI assistance allowed | human merge decision after AI review |
| cslib, formal-conjectures | follow Mathlib policy: no LLM-written comments/descriptions | our PRs there are in tension with policy; outcomes partly policy |
| rust-analyzer | bans autonomous-agent PRs | the one closed PR is a policy outcome |
| mpmath, tessera, clean, physlib, FLT, abx, anchor | no written AI policy found (or not checked: physlib) | closest to the literature setting |

Mathlib itself is not in our data. Any claim about "Mathlib-family" outcomes from these numbers
would be an extrapolation.
