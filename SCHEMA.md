# SCHEMA: units, fields, definitions (contrib-observatory, extract-v3 / kw-v1 / metrics-v2)

Written so a third party can recompute every number from `raw/` with `make`. Code references
are to `pipeline/*.py`; where a definition and the code disagree, the code is the bug.

## 1. Units of analysis

| unit | file | one row per | key |
|---|---|---|---|
| PR | `out/prs.jsonl` | external PR authored by a tracked account | `repo#num` |
| comment | `out/comments.jsonl` | review / inline review comment / conversation comment by anyone other than the author accounts and `[bot]` logins | sha1 of (repo, pr, who, kind, at, path, body) |
| finding | `out/findings.classified.jsonl` | one reviewer ask (see §2) | sha1 of (comment id, index) |
| rubric thread | `out/threads.jsonl` | (repo, PR, rubric name) for AI-rubric comments | (repo, pr, rubric) |

"External" = repository owner is not one of the author accounts (`pr-ledger.py`, `own`).
Author accounts tracked now: `weiscadence`, `jiggy-cadence` (README §Adding data).

## 2. Findings

* **AI-rubric comment** with verdict 🟡 (`request`) or ⛔ (`block`): each line of the form
  ``- `path:line` — text`` (before "Reply in this thread") is one finding. If the comment has no
  such bullet, its first prose paragraph is the finding. ✅ comments are **passes**, not findings.
* **Any other non-empty, non-machine comment** (human, ai_assisted, bot): the whole comment is one
  finding. A long multi-item AI review (e.g. TauCetiRoadmap "🤖 AI review ... F01, F02 ...") is
  therefore one finding, labelled by its first item. This undercounts asks from those reviewers.
* **Ask** = finding whose class is not `non-actionable` (thanks, LGTM, "this landed", APPROVE
  verdicts, notices, supersede messages).

## 3. Fields

### 3.1 Outcome (PR, from `scripts/pr-ledger.py`, unchanged)
* `landed` = `merged_at` set, OR state closed with title prefix `[Merged by Bors]`.
  `via` = `merged` | `bors`.
* `closed_unmerged` = closed and not landed. `open` = state open at snapshot time.
* `merger` = `merged_by`; when null (merge queue), the actor of the last merged/closed event;
  for Bors, `closed_by`. `merger_is_bot` = login ends in `[bot]`.

### 3.2 Reviewer type (comment level, `extract.py:reviewer_type`, first rule wins)
| type | rule | confidence |
|---|---|---|
| empty | body blank (bare APPROVE/CHANGES_REQUESTED shell) | high |
| ai_rubric | body has `<!--tauceti-rubric:NAME-->` | high (machine marker) |
| ai_rubric_reply | body has `<!--tauceti-reply` (rubric answering a contest) | high |
| machine_meta | body has `<!--tauceti-meta`, `-scoreboard`, `-review-batch` | high |
| bot | login ends `[bot]` or in `AGENT_LOGINS` (user_0e2f414652, user_f626ff537e, user_3c5c3a99bc) | medium |
| ai_assisted | self-label: `:robot:`, 🤖, "AI review", "AI-generated", "AI-assisted", "assistance of an AI", "on X's behalf", "Claude+Codex", a `claude-*` id | medium |
| human | none of the above | medium: only means *no AI marker* |

The rubric marker test precedes the meta test because rubric comments also embed a meta blob.
The account posting a rubric comment (e.g. a maintainer's login) does not change its type; the
rubric text is produced by a CLI run under that account (inference from `cli_sha` fields; see
guides/review-lessons.md §0).

### 3.2b Reviewer model (extract-v3, `extract.py:run_info`)
Only for `ai_rubric` / `ai_rubric_reply` comments. `reviewer_model` = `provider/model` from the single run in
the `<!--tauceti-meta:v1 {...}-->` blob (`runs[0]`), e.g. `codex/gpt-5.6-sol`, `pi-codex/gpt-6.2-sol`;
`reviewer_model_src` = `meta`. Fallback (unused on the pinned snapshot): the backticked model in the heading.
`run_verdict` = that run's verdict (`approve` / `request_changes` / `block`; equals the comment's ✅/🟡/⛔ on all 173),
`submitted_by` = account that ran the CLI. The heading shows the model only on 🟡/⛔; a comment edited to a bare ✅
loses it there but keeps the meta blob, which is why 173/173 are known, not 95/173. Because edits overwrite the
comment, `approve` means "now ✅", not "first-pass approve". `prs.reviewer_models` = sorted set per PR.
Provider prefix `pi-` is kept as a separate model label (a different harness for the same model family).

**PR-level reviewer type** = the first of ai_rubric > human > ai_assisted > bot present among
its comments (incl. rubric replies); `none` if no comments at all.

### 3.3 Finding taxonomy (`classify.py`, version `kw-v1`)
Single label per finding, ordered keyword rules, first match wins (order = list below).
| class | meaning |
|---|---|
| policy | repository AI / CLA / licence policy |
| non-actionable | thanks, LGTM, approve verdict, notices; excluded from asks |
| correctness | statement, claim or formula is false, or does not elaborate as written; counterexamples |
| root-cause | fix the cause rather than the symptom (e.g. restore the lost attribute) |
| tests | where or whether tests are added; tests that do not bite |
| ci | CI failing, workflow, build gate |
| attribution | citations, credit, source locators, `Roadmap:` lines |
| scope | revert unrelated hunks, split into a separate PR, premature/off-roadmap work, description claims more than the diff |
| reuse | duplicates an existing result or reproves it; wrappers, aliases, redundant special cases |
| docs | docstrings, module docs, PR description accuracy, Q-blocks, overclaims in prose |
| placement | wrong file or module, unused imports |
| proof-quality | brittle `rw`/`simp` chains, undocumented `show`, long proofs, golfing |
| naming | declaration names **and namespaces** |
| generality | unnecessary hypotheses, over-specialised types, canonical facts left to callers |
| api-design | public/private, `@[simp]`, exposed intermediates, exports |
| other | no rule fired |

Hand-labelling conventions used for the gold set (same rules a re-labeller should apply):
namespace moves are `naming`; file moves and imports are `placement`; a false prose claim in a
docstring is `docs`, a false Lean statement is `correctness`; a multi-item comment is labelled
by its first item.

### 3.4 Other fields
* `created_at` (PR), from `raw/pr-meta.json` (`fetch_meta.py`, GitHub pulls API).
* `month` = `created_at[:7]`.
* `first_review_at` = earliest comment of type ai_rubric, ai_rubric_reply, human, ai_assisted or bot.
  `first_human_review_at` = earliest human or ai_assisted comment.
* **time-to-first-review** = `first_review_at − created_at` in hours; computed only where both exist.
* **rounds** (`rubric_rounds`) = max number of rubric comments in any one thread of the PR (each
  re-raise after a push posts a new comment; in-place edits do not count). 0 = no rubric review.
* `lean` = repo in `LEAN_REPOS` (TauCeti, cslib, clean, formal-conjectures, physlib, FLT).
  TauCetiRoadmap is excluded (Markdown and Lean sketches with `sorry`).
* `human_approved` = an APPROVED review by a human or ai_assisted account.
* **author model** (extract-v4) = PR-body declaration (single id `claude-<family>-<n>`, `gpt-<n>…`, `kimi-k<n>…`;
  `multiple:` if several) if present, else the `proven` entry of `raw/provenance-backfill-*.jsonl` (evidence per PR in
  `provenance/`); else `unknown`. `author_model_source` = `pr_body` | `backfill_proven`. A backfill `likely` entry goes
  only to `author_model_likely` (and `author_family_likely`) and is shown as separate `likely:` rows; it never fills
  `author_model`. `author_family` = opus | fable | sonnet | haiku | gpt | kimi, `mixed` for `multiple:`, `unknown`.
  Exact ids are never merged (`claude-opus-5` != `claude-opus-5-5`). Nothing is inferred from dates or habit.
* **n<5 rule** (metrics-v3): a cell with fewer than 5 observations (resolved PRs for a merge rate, reviewed PRs for friction,
  comments for the grid, findings for a class cell) is marked "too small" and not interpreted. Proportions carry Wilson 95%;
  mean open asks carry a seeded bootstrap 95% interval.

### 3.5 Thread resolution (ai_rubric only)
* `resolved` = last comment in the thread is ✅.
* `never_resolved` = last comment flagged (🟡/⛔) and the PR is landed or closed.
* `open` = last comment flagged and PR open.
* `recurred_loose` = thread has ≥2 comments (the rubric raised the topic again in a later round).
* `recurred_strict` = some ✅ comment is followed by a later flagged comment (it came back after
  we thought it was fixed).
* `blocked` = any ⛔ in the thread.
Human findings: see §3.6.

### 3.6 Human-finding resolution (extract-v2)
`review-harvest.py` (2026-11-25) adds to each row: `id` (GitHub database id), and for inline
comments `review_id`, `in_reply_to`, `thread_id` (GraphQL review-thread node id) and `resolved`
(the thread's `isResolved`). Old rows lack these fields; readers treat missing as null.
* unit = ask (§2) from a human, ai_assisted or bot comment.
* `resolved` = the ask is an inline comment whose review thread has `isResolved = true` at
  snapshot time; `unresolved` = `isResolved = false`; `unknown` = no thread data (review bodies,
  conversation comments, or a snapshot harvested before the thread fields existed).
* "Resolved" is a GitHub UI state anyone with write access can set. It does not prove the ask
  was addressed, only that someone closed the thread.
The pinned snapshot (2026-11-25 19:42Z) predates the fields, so every human ask there is unknown.

## 4. Metrics (`metrics.py`)
1. **Merge rate** = landed / (landed + closed_unmerged); open excluded. 95% Wilson interval.
   Reported overall, by repo, by PR-level reviewer type.
2. **Friction (open asks) per PR** = number of asks on the PR (✅ passes and non-actionable
   excluded). Averaged over PRs with any review comment. Replaces the older
   `review-harvest.py` friction (CHANGES_REQUESTED + inline count), which counted ✅ edits.
3. **Recurrence rate** = recurred_loose threads / all rubric threads (Wilson CI); strict count also given.
4. **Top failure classes** = asks per class and distinct PRs per class.
5. **Trend** = per month opened: merge rate (Wilson), mean asks (percentile bootstrap, 2000
   resamples, seed 0), with n. A difference is reported only where 95% intervals do not overlap,
   and that is computed by `report.py:trend_note`, not typed.
6. **Human-merged count** = landed with a non-bot merger.
7. **Time to first review**, **rounds**: medians as defined in §3.4.
8. **Verified subset** = landed ∧ lean ∧ (human merger ∨ human_approved).
   **Strict verified** = verified ∧ the PR's type-check check run concluded `success` ∧ the repo's
   CI rejects `sorry`. Per-repo rules and per-PR runs are in `raw/ci-evidence.json`, collected
   by hand with `gh api` (workflow file at the run's head sha, lakefile options, check runs,
   `sorry|admit|native_decide|axiom` in the added diff lines). A repo counts as rejecting `sorry`
   if its build fails on warnings (`--wfail`/`--iofail`) or runs an axiom audit, and its default
   branch does not contain `sorry`. Verified PRs that fail the strict rule are `typecheck_only`.
   Neither level proves that a statement means what its docstring says. Check runs are on the
   PR head; a squash merge commit is a different sha, and its own CI run was not checked.
9. **Classifier agreement** = per-class precision/recall vs `gold/gold-40.jsonl`; exact
   agreement with Wilson CI; rubric-tag agreement as a secondary, optimistic reference.
10. **Inter-rater agreement** (`gold/score-second.py LABELS.csv`) = Cohen's kappa,
   κ = (p_o − p_e)/(1 − p_e) with p_e from each rater's marginal label frequencies; reported for rater 2 vs
   gold, and for the classifier vs rater 1, rater 2 and the consensus (items where both raters agree).

## 5. Versioning
`EXTRACT_VERSION`, `CLASSIFIER_VERSION`, `METRICS_VERSION` are constants in the scripts.
Any rule change bumps the version, and the gold agreement must be re-reported.
extract-v4 adds author_family, author_model_likely, author_family_likely, author_model_backfill_conflict and joins the backfill into author_model (comment ids unchanged);
extract-v3 adds reviewer_model* / run_verdict / submitted_by and prs.reviewer_models (comment ids unchanged);
extract-v2 only added pass-through fields; the comment and finding ids are unchanged, so the gold
ids still resolve. Do not tune rules
on the gold file. If you tune, draw a new gold sample with a new seed.
