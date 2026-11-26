# Refetching the raw data

The public copy does not include raw GitHub pages, because PR bodies, commit messages and review comments were
written by other people and are not ours to relicense (see LICENSE-DATA.md). What ships instead:

* the derived tables (`field/census/*.jsonl`, `out/*.jsonl`, `bench/data/`), with logins pseudonymised and free
  text replaced by a SHA-256 prefix and a length;
* the seals of the original pages (`field/raw-census-2026-11-25/SHA256SUMS`, `field/raw-bodies-2026-11-25/SHA256SUMS`,
  `raw/SHA256SUMS`) and the seeded sample lists (`field/raw-census-2026-11-25/sample-*.txt`);
* the fetch scripts.

What runs offline from the public copy: `make`, which checks every shipped file against its seal and then runs
`make bench` (rebuilds and rescores the benchmark from the shipped census tables; `git status` stays clean
afterwards, and CI checks that on every push). What needs a refetch: the full census and case study, because they
verify and parse the raw pages. Once `raw/pr-meta.json` is present, `make` switches to the full rebuild.

To refetch (read-only, needs your own `gh` login; a full census is roughly 10k GraphQL points):

    python3 field/census.py meta TauCetiProject/TauCeti
    python3 field/census.py meta google-deepmind/formal-conjectures
    python3 field/census.py meta leanprover-community/mathlib4 --since 2025-06-15
    for r in TauCetiProject__TauCeti google-deepmind__formal-conjectures leanprover-community__mathlib4; do
      python3 field/census.py bodies ${r/__//} field/raw-census-2026-11-25/sample-$r.txt
    done
    python3 pipeline/fetch_meta.py          # case-study PR metadata (Appendix A)

GitHub content changes: comments get edited or deleted and PRs get relabelled. A refetch will therefore not match
every seal. `sha256sum -c` tells you which pages changed. The derived tables in this copy are the 2026-11-25 state.
