# Privacy

## Who runs this
The project is run by Jiggy, who operates the GitHub accounts `weiscadence` and `jiggy-cadence`. AI agents
working under Jiggy's direction open pull requests from those accounts to some of the repositories measured here
(Appendix A of `REPORT.md`). Jiggy chose to have the name and both accounts linked to this dataset. They are named
in the public copy and are not pseudonymised. Some of the case-study PR bodies say so too.

## What this project contains
* Public GitHub data. PR metadata, PR bodies, commit messages and review comments from public repositories,
  fetched read-only through the GitHub GraphQL and REST APIs with the operator's own login. Nothing private or
  authenticated-only is collected.
* Our own labels. Declaration flags, comment types, finding classes, the gold set and the benchmark labels.
* Private provenance (not shared). The author model of some case-study PRs was established from the
  operator's private session logs. That evidence lives in `provenance/`, which never goes into the public copy.

## What the public copy (`make public` -> `dist-public/`) leaves out or changes
* Other people's text. PR titles and bodies, commit messages and comment bodies were written by other people.
  GitHub's terms do not let us relicense them (see `LICENSE-DATA.md`). So the public copy contains no raw
  pages. Every free-text field in the tables becomes a 12-hex SHA-256 prefix plus a length, and the hand-built
  gold packets that quote comments are dropped. The seals (`SHA256SUMS`), the seeded sample lists and the fetch
  scripts ship instead (`FETCH.md`).
* Other people's logins. Every third-party login in the tables and reports (authors, commenters, mergers,
  rubric submitters; 1,600+ accounts) becomes `user_<10 hex>`, the SHA-256 of the login. That is stable across
  files, so per-account analysis still works. It is pseudonymous, not anonymous: anyone with the public GitHub
  data can rebuild the mapping. Per-account findings (for example, that one account's batch of declared PRs explains
  most of a repo's declared/undeclared gap) are kept in that pseudonymised form, because they change the reading of
  the numbers. Exceptions: bot accounts (`…[bot]`) and three agent-account names written into the classifier code
  (`pipeline/extract.py`), which are needed to reproduce the comment typing.
* The benchmark uses its own sequential ids (`author_0001`, …), numbered by first PR.
* Left out entirely: `provenance/`, `out-refreshed/`, `pipeline/refresh.sh` (calls the operator's private
  tools), and internal report paths in `raw/ci-evidence.json`. The evidence text and session references in
  `raw/provenance-backfill-*.jsonl` become `redacted`; the pipeline reads only the PR key, model and confidence.
* `make public` then fails if any file still matches a private pattern (local paths, internal tool or session
  names, host details, key prefixes), contains a third-party login outside code, contains a free-text table field,
  contains a raw page, or is a benchmark file without the canary. It writes `PUBLIC-MANIFEST.txt` (every shipped
  file with size and hash).

## Removal
Anyone who wants their pseudonymous rows dropped can open an issue on the public repository; they are removed at
the next refresh. GitHub's Acceptable Use Policies (section 8) require prompt handling of such requests.

## Git history
The public repository is created fresh from `dist-public/` with a single initial commit. The working repository's
history is never pushed: it contains `provenance/` and the raw pages.

## No credentials
No API keys or tokens are stored anywhere in the project. Fetching uses the caller's own `gh` login.

## Contact
No one was contacted, and nothing was posted, while collecting this data.
