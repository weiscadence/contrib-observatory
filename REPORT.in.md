# Contribution observatory: report (generated; do not edit REPORT.md, edit REPORT.in.md)

Data as of <!--asof--><!--/asof-->. Author accounts: weiscadence, jiggy-cadence (one AI agent,
"Cadence", run by one human operator). Definitions: SCHEMA.md. Literature comparison: FIELD.md.
Every number below is stamped from `out/metrics.json` by `scripts/stamp-numbers.py`; every table
is rendered from `out/tables.json`. Rerun with `make`.

## 1. Outcomes

External PRs: <!--n:prs_total--><!--/n-->. Landed <!--n:prs_landed--><!--/n--> (plain merge
<!--n:landed_merge--><!--/n-->, Bors <!--n:landed_bors--><!--/n-->), closed unmerged
<!--n:prs_closed--><!--/n-->, still open <!--n:prs_open--><!--/n-->.
Merge rate over resolved PRs: <!--n:prs_landed/(prs_landed+prs_closed)%--><!--/n--> (95% Wilson
interval <!--n:merge_rate_lo--><!--/n-->–<!--n:merge_rate_hi--><!--/n--> %).

Landed by a human merger: <!--n:landed_human_merger--><!--/n-->; by a bot account:
<!--n:landed_bot_merger--><!--/n-->. Human-merged PRs: <!--list:landed_human_merger--><!--/list-->

### 1.1 By repository
<!--table:by_repo-->

### 1.2 By reviewer type
A PR's reviewer type is the strongest reviewer class that commented on it (ai_rubric > human >
ai_assisted > bot > none; SCHEMA.md §3).
<!--table:by_reviewer_type-->

Reviewer type is confounded with repository: ai_rubric means TauCeti, and the human group is the
small outside repos. This table describes who reviewed; it does not compare the reviewers.

## 2. The verified subset

PRs to Lean repositories: <!--n:lean_prs--><!--/n-->, of which <!--n:lean_landed--><!--/n--> landed.
A Lean merge implies the merged code type-checked in the repository's CI (SCHEMA.md §4.8 says
what that does and does not prove). Landed in Lean **and** signed off by a human (human merger or
human APPROVED review): <!--n:verified--><!--/n-->: <!--list:verified--><!--/list-->.
The other <!--n:lean_landed_bot_only--><!--/n--> Lean landings were merged by a bot after AI-rubric
review only (TauCeti's design), so they are type-checked but have no human sign-off.

**CI check (per repo, `raw/ci-evidence.json`).** For each Lean repo we read the CI workflow
and lakefile, and for each verified PR the type-check check run on its head commit. Strict
verified (type-check run succeeded **and** the repo's CI rejects `sorry`):
<!--n:verified_strict--><!--/n-->: <!--list:verified_strict--><!--/list-->. Type-checked only
(the repo lets `sorry` through): <!--n:verified_typecheck_only--><!--/n-->:
<!--list:verified_typecheck_only--><!--/list-->. physlib's CI builds with `--iofail`, but its
default branch contains `sorry`, so we do not count its CI as a sorry gate. The PR's own diff adds no
`sorry`, but that is a diff check, not a CI guarantee.
<!--table:ci_rules-->

<!--table:verified_evidence-->

## 3. Who reviews

Harvested review comments: <!--n:comments_total--><!--/n-->. AI rubric pipeline
<!--n:comments_ai_rubric--><!--/n-->, rubric replies <!--n:comments_ai_rubric_reply--><!--/n-->,
machine metadata <!--n:comments_machine_meta--><!--/n-->, self-labelled AI-assisted
<!--n:comments_ai_assisted--><!--/n-->, no AI marker ("human") <!--n:comments_human--><!--/n-->,
empty <!--n:comments_empty--><!--/n-->. So <!--n:comments_human/comments_total%--><!--/n--> of
comments carry no AI marker.

### 3.1 Reviewer type is set by the comment marker, never by the login
Rubric-engine output is posted under maintainers' own accounts. Of the <!--n:rubric_comments--><!--/n-->
rubric comments, <!--n:rubric_under_human_login--><!--/n--> sit under <!--n:rubric_human_login_accounts--><!--/n-->
non-agent logins and only <!--n:rubric_under_agent_login--><!--/n--> under the known agent accounts. Typing by login would
have counted those as human. `extract.py` already tests the marker first, so the counts in §3 (human
<!--n:comments_human--><!--/n-->, none of them from TauCeti) did not change when this section was added. The
login-based miscount was in `field/report.py` (FIELD side, see `field/REPORT-FIELD.md`). Per login:
<!--table:rubric_by_login-->

### 3.2 Which model reviews our TauCeti PRs (the 29 in this dataset, not TauCeti overall)
Unit: one rubric comment (its `tauceti-meta` blob carries `runs[0].provider/model`; SCHEMA §3.2b). Model known for
<!--n:rubric_model_known--><!--/n--> of <!--n:rubric_comments--><!--/n--> rubric comments over
<!--n:reviewer_prs--><!--/n--> PRs: <!--n:reviewer_models_n--><!--/n--> models, <!--n:reviewer_family_codex--><!--/n-->
comments from codex-family (incl. pi-codex) and <!--n:reviewer_family_claude--><!--/n--> from claude. The heading shows the
model only on 🟡/⛔ comments; comments later edited to ✅ keep it in the meta blob (the two sources agree on every
comment that has both).
<!--table:reviewer_models-->

How to read it. (a) Comments are overwritten in place, so "now ✅" is the share of a model's comments that
stand at pass after the fix, not a first-pass approval rate; the original request_changes text is gone. (b) Models
are confounded with time and PRs: see first/last seen; gpt-5.6-sol covers July–September, most others one or two
PRs. Models with n < 20 have intervals too wide to rank. No ranking of models is supported.

What each model flags (flagged / all comments of that model, per rubric; · = none issued):
<!--table:model_rubric-->

### 3.3 Author model × reviewer model
Author model per PR (§9): PR-body declaration, else a *proven* backfill entry; `likely` entries are shown as
separate `likely:` rows and never merged into the known ones; `unknown` stays unknown. The author is known for
<!--n:grid_author_known_prs--><!--/n--> of the <!--n:reviewer_prs--><!--/n--> PRs reviewed by the rubric engine. The grid has
<!--n:grid_cells--><!--/n--> exact-id cells, <!--n:grid_cells_small--><!--/n--> of them with n < <!--n:small_threshold--><!--/n--> comments
(**too small**: no conclusion drawn from those cells; `unknown` is a row, not a result). Flagged = rubric comment still at 🟡/⛔
(comments are edited in place, so this is not a first-pass rate; see §3.2). Unit of the main column is the comment; the
last two columns count PRs. A PR can be reviewed by several models, so PR shares do not sum to 100.

By family (author line × reviewer vendor; pi-codex counted as codex):
<!--table:author_x_reviewer_family-->

By exact ids:
<!--table:author_x_reviewer-->

Date confound, by comment month (author model and reviewer model both changed over the window; a cell compares
nothing unless the same month holds both authors and both reviewers):
<!--table:author_x_reviewer_month-->

Reading: comparisons across rows of the family grid mix months and PRs. The only same-month, same-reviewer contrasts
are the ones visible in the month table above, and they hold too few comments per cell to rank anything. This grid
supports no claim that same-vendor review is kinder or harsher than cross-vendor review.

## 4. Friction (open asks)

Findings extracted: <!--n:findings_total--><!--/n-->; actionable asks (not ✅ passes, not
thanks/notices): <!--n:findings_asks--><!--/n-->. Over the <!--n:prs_reviewed--><!--/n--> reviewed
PRs, mean open asks per PR = <!--n:friction_mean_x100/100--><!--/n-->, median
<!--n:friction_median--><!--/n-->. Landed with zero open asks: <!--n:prs_zero_friction_landed--><!--/n-->
of <!--n:prs_landed--><!--/n-->.

Time to first review (any reviewer, incl. the AI rubric): median <!--n:ttfr_median_h--><!--/n--> h
over <!--n:ttfr_n--><!--/n--> PRs. Time to first non-rubric review: median
<!--n:ttfr_human_median_h--><!--/n--> h over <!--n:ttfr_human_n--><!--/n--> PRs.

## 5. Failure classes

Classifier kw-v1 over the asks; <!--n:n_classes_used--><!--/n--> classes occur.
<!--table:classes-->

## 6. Resolution and recurrence (AI-rubric threads, TauCeti only)

Rubric threads (PR × rubric): <!--n:threads_total--><!--/n-->. Resolved (last comment ✅)
<!--n:threads_resolved--><!--/n-->; never resolved (PR closed or landed with the ask still
flagged) <!--n:threads_never_resolved--><!--/n-->; open <!--n:threads_open--><!--/n-->.
Re-raised in a later round (≥2 comments): <!--n:threads_recurred_loose--><!--/n-->
(<!--n:threads_recurred_loose/threads_total%--><!--/n-->, 95% CI
<!--n:recur_loose_lo--><!--/n-->–<!--n:recur_loose_hi--><!--/n--> %). Came back after a ✅
(strict recurrence): <!--n:threads_recurred_strict--><!--/n-->. Rounds per PR (max comments
in one rubric thread): median <!--n:rubric_rounds_median--><!--/n-->, max
<!--n:rubric_rounds_max--><!--/n-->.

Blocking (⛔) threads: <!--n:threads_blocked--><!--/n--> on <!--n:prs_blocked--><!--/n--> PRs, of
which <!--n:prs_blocked_closed--><!--/n--> closed unmerged: <!--list:prs_blocked--><!--/list-->.

### 6.1 Human-finding resolution
Asks from human, ai_assisted and bot comments: <!--n:hasks_total--><!--/n-->. With review-thread
data: <!--n:hasks_total-hasks_unknown--><!--/n--> (resolved <!--n:hasks_resolved--><!--/n-->, unresolved
<!--n:hasks_unresolved--><!--/n-->, in <!--n:hasks_threads--><!--/n--> threads); unknown
<!--n:hasks_unknown--><!--/n-->. Only inline review comments have threads. The pinned snapshot
predates the harvest's thread fields, so in the pinned build every ask is unknown. A `make refreshed`
build of a newer snapshot reports the measured split (SCHEMA.md §3.6). "Resolved" means someone clicked Resolve; it does not show that the ask was addressed.
<!--table:resolution_human-->

## 7. Trend (by month the PR was opened)
<!--table:trend-->

Intervals: merge rate = Wilson 95%; mean asks = percentile bootstrap (2000 resamples, seed 0;
n/a when n < 2). Interval check (computed): <!--table:trend_note-->
Repository mix also changes by month, so a month difference is not an agent-learning effect.
TauCeti's early months look cleaner partly because resolved rubric findings lose their text
(LIMITATIONS 5). The July-vs-November asks gap is at least partly that artefact, not evidence of decline.

## 8. Classifier agreement with the hand-labelled gold set

Gold: <!--n:gold_n--><!--/n--> findings sampled at random (seed 20261125) and labelled by hand
before the classifier was written (`gold/gold-40.jsonl`). Exact agreement
<!--n:gold_agree--><!--/n-->/<!--n:gold_n--><!--/n--> (<!--n:gold_agree/gold_n%--><!--/n-->,
95% CI <!--n:gold_lo--><!--/n-->–<!--n:gold_hi--><!--/n--> %).
<!--table:gold-->

Confusions:
<!--table:gold_confusion-->

Secondary reference: agreement with the rubric's own tag on the
<!--n:rubric_ref_dev_n--><!--/n--> rubric findings outside the gold set (the set the rules were
tuned on, so this is optimistic): <!--n:rubric_ref_dev_agree--><!--/n-->
(<!--n:rubric_ref_dev_agree/rubric_ref_dev_n%--><!--/n-->).

Second labeller: `gold/blind-packet-01.md` … (taxonomy plus the 40 items, no labels, each part
under 3500 characters) is ready for a blind second labeller. `gold/score-second.py LABELS.csv`
reports Cohen's kappa against our gold, and classifier agreement against each rater and against
the consensus. No second labels exist yet.

## 9. Author model
Source rule (`raw/provenance-backfill-2026-11-25.jsonl`, sealed in `raw/SHA256SUMS`; evidence per PR in `provenance/`):
author model = PR-body declaration if present, else backfill `proven`; backfill `likely` is a separate column; the rest
stay `unknown`. Backfill and PR body disagree on <!--n:author_conflicts--><!--/n--> PRs. Known for
<!--n:author_model_known--><!--/n--> of <!--n:prs_total--><!--/n--> PRs (<!--n:author_from_body--><!--/n--> from the PR body,
<!--n:author_from_backfill--><!--/n--> from the backfill); likely only: <!--n:author_likely_n--><!--/n-->; unknown:
<!--n:author_unknown_n--><!--/n-->. Exact ids are kept as written (`claude-opus-5` and `claude-opus-5-5` are different ids,
not merged); families are opus / fable / sonnet; PRs with several models are `mixed`
(<!--n:author_mixed_n--><!--/n--> PRs).
<!--table:author_model-->

<!--table:author_likely-->

### 9.1 Merge rate and friction by author model
Merge rate = landed / (landed + closed unmerged), open PRs excluded, Wilson 95%. Friction = open asks per reviewed PR (§4;
bootstrap 95% interval for the mean, seed fixed; zero-ask share has a Wilson interval). Cells with fewer than
<!--n:small_threshold--><!--/n--> observations (resolved PRs for the rate, reviewed PRs for friction) are marked **too small**.
Merge rate and friction are not comparable across rows: author model is confounded with month (the fable PRs were all opened in November, §9.3)
 and with repository (the rubric reviewer exists only on TauCeti). Read §9.3 before any comparison.
<!--table:author_family_outcomes-->

By exact id:
<!--table:author_exact_outcomes-->

### 9.2 Finding classes by author family
Cell = asks of that class over all open asks on that group's PRs (same classifier as §5, kw-v1, agreement above). A cell
with fewer than <!--n:small_threshold--><!--/n--> findings is **too small**.
<!--table:author_classes-->

### 9.3 By month opened
Both author model and reviewer model changed over time, so each author family is shown per month. Months where a group has
n &lt; <!--n:small_threshold--><!--/n--> are marked; <!--n:month_cells_small--><!--/n--> of <!--n:month_cells--><!--/n--> author-month cells are
too small on merge rate.
<!--table:author_month-->

## 10. Snapshot refresh check
`make refresh` writes a new dated `raw/snapshot-YYYY-MM-DD/` and never touches the pinned
`raw/snapshot/`. `make` builds the pinned snapshot; `make refreshed [SNAP=…]` builds a refreshed one
into `out-refreshed/<SNAP>/`. Pinned vs latest refreshed:
<!--table:snapshot_diff-->

## LIMITATIONS

1. **Small n.** <!--n:prs_total--><!--/n--> PRs, <!--n:prs_landed+prs_closed--><!--/n--> resolved.
   Per-repo rates outside TauCeti rest on 1–9 PRs; read the intervals, not the point estimates.
2. **One operator, one agent identity.** All PRs come from one human-run agent setup, so nothing
   here separates "AI agents" from "this agent with this operator's choices" (target selection,
   when to give up, how much the operator steered). Model versions changed during the window.
3. **Reviewer-type classification is marker-based.** A comment counts as human only because it
   has no AI marker; a human may have pasted AI output without labelling it. Rubric attribution
   is high-confidence (HTML marker); the rest is medium (SCHEMA.md §3.2).
4. **Classification uncertainty.** kw-v1 agrees with the gold labels on
   <!--n:gold_agree/gold_n%--><!--/n--> of findings (interval above). The gold set has one
   labeller, no inter-rater check, and several classes with support of 1–2. Class counts are
   ±1–3 per class at this n. **Leakage caveat:** the labeller (the same agent that wrote the
   rules) had read the gold texts before writing kw-v1. A few phrase rules (`this landed`,
   `security notice`, `between we've checked everything`, `switch all other`) match gold items
   verbatim. The gold agreement is therefore optimistic. A clean estimate needs a new sample
   labelled by someone else. The blind packet for that (`gold/blind-packet-*.md`) exists; no
   second labels have come back yet, so there is still no inter-rater number.
5. **Lost text.** TauCeti rubric comments are edited in place to ✅ when resolved, so resolved
   findings keep only their thread, not their text. Asks are therefore counted on unresolved
   text, and early PRs look cleaner than they were. Recurrence counts re-raises, not text identity.
6. **Policy-restricted repos.** Mathlib-family repos (cslib, formal-conjectures; Mathlib itself is
   not in the data) forbid LLM-written comments and descriptions, and rust-analyzer forbids
   autonomous agents opening PRs. Outcomes there partly measure policy fit, not code quality.
   See FIELD.md.
7. **Confounding.** Reviewer type, repository and month are entangled. No causal claim is made.
8. **Snapshot.** Open PRs will change outcome; the snapshot is pinned in `raw/snapshot/` with
   checksums in `raw/SHA256SUMS`. Refreshed snapshots sit beside it (§10); `pr-meta.json` is
   cached, so `closed_at`/`merged_at` for PRs already cached are not updated (the ledger's
   bucket is, and outcomes use the bucket).
9. **CI evidence is hand-collected and partial.** `raw/ci-evidence.json` reads workflows at the
   PR-run head sha and lakefiles at the default branch. Per-PR check runs are on the PR head
   commit, not on the squash/merge commit. The physlib "sorry passes CI" judgment rests on
   `sorry` being present on its default branch; we did not find which mechanism lets it pass.
   TauCeti's sorry gate is its axiom audit (lakefile + shared TauCetiTools workflow), read at
   HEAD only, not at each PR's merge time.
10. **Human resolution = GitHub "Resolved" state.** Measurable only for inline threads, only in
   snapshots harvested after 2026-11-25. Review bodies and conversation comments stay unknown.
