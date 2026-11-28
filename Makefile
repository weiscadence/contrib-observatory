# Offline by default: everything regenerates from the pinned snapshot in raw/.
# `make refresh` pulls a new snapshot from GitHub (network), then `make` again.
PY := python3 -I

# A public clone ships the derived tables but not the raw third-party pages (see FETCH.md).
# HAVE_RAW is empty there; `make` then verifies the shipped files and rebuilds the benchmark,
# and the census rules below are switched off so they cannot overwrite the shipped tables.
HAVE_RAW := $(wildcard raw/pr-meta.json)

# Latest refreshed snapshot (raw/snapshot-YYYY-MM-DD*), diffed against the pinned one; "none" if absent.
LATEST := $(lastword $(sort $(wildcard raw/snapshot-2*)))
SNAP ?= $(notdir $(LATEST))

ifeq ($(HAVE_RAW),)
all: verify-public bench
	@echo "public clone: shipped files verified, benchmark rebuilt. The full census needs the raw pages; see FETCH.md."
else
all: verify-snapshot field/REPORT-CENSUS.md field/REPORT-FIELD.md out/prs.jsonl out/findings.classified.jsonl out/metrics.json out/snapshot-diff.json REPORT.md FIELD.md gold/blind-packet.md checksums
endif

verify-snapshot:
	cd raw && sha256sum -c --quiet SHA256SUMS
	cd field/raw-bodies-2026-11-25 && sha256sum -c --quiet SHA256SUMS
	cd field/raw-census-2026-11-25 && sha256sum -c --quiet SHA256SUMS

# public clone: raw third-party bodies are not shipped (see FETCH.md). Verify every file that IS shipped.
verify-public:
	cd raw && grep -v '#' SHA256SUMS | sha256sum -c --quiet
	grep -v '  Makefile$$' PUBLIC-MANIFEST.txt | awk '{print $$1"  "$$3}' | sha256sum -c --quiet
	$(PY) pipeline/stamp-numbers.py out/metrics.json README.md
.PHONY: verify-public

# README.md quotes the pinned snapshot's PR count and date; both are stamped from out/metrics.json, never typed.
# verify-public runs the same stamp as a dry run and fails if the README disagrees with the pinned metrics.
readme:
	$(PY) pipeline/stamp-numbers.py out/metrics.json README.md --write
.PHONY: readme

# field census (headline): offline from the sealed field/raw-census-2026-11-25/ (fetched by field/census.py)
ifneq ($(HAVE_RAW),)
field/REPORT-CENSUS.md: field/census_build.py field/census_report.py field/collect.py field/raw-census-2026-11-25/SHA256SUMS
	nice -n 19 $(PY) field/census_build.py
endif

# field/: offline from field/prs.jsonl + field/raw-bodies-2026-11-25/ (fetched once by field/collect_bodies.py --fetch)
field/REPORT-FIELD.md: field/report.py field/tauceti_types.py field/prs.jsonl field/raw-bodies-2026-11-25/SHA256SUMS
	$(PY) field/report.py >/dev/null

out/prs.jsonl: pipeline/extract.py raw/snapshot/* raw/pr-meta.json raw/ci-evidence.json $(wildcard raw/provenance-backfill-*.jsonl)
	$(PY) pipeline/extract.py

out/findings.classified.jsonl: pipeline/classify.py out/prs.jsonl
	$(PY) pipeline/classify.py

out/metrics.json: pipeline/metrics.py out/findings.classified.jsonl gold/gold-40.jsonl
	$(PY) pipeline/metrics.py

out/snapshot-diff.json: pipeline/snapdiff.py raw/snapshot/* .FORCE
	$(PY) pipeline/snapdiff.py raw/snapshot $(if $(LATEST),$(LATEST),none) out/snapshot-diff.json

gold/blind-packet.md: gold/make-packet.py gold/gold-40.jsonl SCHEMA.md out/prs.jsonl
	$(PY) gold/make-packet.py

REPORT.md: pipeline/report.py REPORT.in.md out/metrics.json out/snapshot-diff.json field/REPORT-CENSUS.md field/assemble_report.py
	$(PY) pipeline/report.py
	$(PY) pipeline/stamp-numbers.py out/metrics.json REPORT.md --write >/dev/null
	$(PY) field/assemble_report.py

FIELD.md: FIELD.in.md out/metrics.json
	cp FIELD.in.md FIELD.md
	$(PY) pipeline/stamp-numbers.py out/metrics.json FIELD.md --write >/dev/null

checksums:
	sha256sum out/*.json out/*.jsonl REPORT.md FIELD.md field/REPORT-FIELD.md field/stats.json field/REPORT-CENSUS.md field/census/*.jsonl field/census/stats.json gold/blind-packet*.md > out/OUTPUT-SHA256SUMS
	@cat out/OUTPUT-SHA256SUMS

clean:
	rm -f out/*.json out/*.jsonl REPORT.md FIELD.md field/REPORT-FIELD.md field/stats.json field/REPORT-CENSUS.md field/census/prs.jsonl field/census/comments.jsonl field/census/stats.json out/OUTPUT-SHA256SUMS gold/blind-packet*.md

# rerun from scratch twice and diff checksums
check-determinism:
	@test -n "$(HAVE_RAW)" || { echo "needs the raw pages (see FETCH.md); on a public clone use: make bench"; exit 1; }
	$(MAKE) clean all >/dev/null && cp out/OUTPUT-SHA256SUMS out/.run1.sums
	$(MAKE) clean all >/dev/null && diff out/.run1.sums out/OUTPUT-SHA256SUMS && echo "DETERMINISM: identical"

# network: writes raw/snapshot-YYYY-MM-DD[-HHMM]/ only; the pinned raw/snapshot/ is never touched
refresh:
	./pipeline/refresh.sh

# build from a refreshed snapshot into out-refreshed/<SNAP>/ (pinned out/ and REPORT.md untouched)
# usage: make refreshed [SNAP=snapshot-2026-11-25]   (default: latest refreshed dir)
refreshed:
	@test -n "$(SNAP)" && test -d raw/$(SNAP) || { echo "no refreshed snapshot; run make refresh"; exit 1; }
	cd raw/$(SNAP) && sha256sum -c --quiet SHA256SUMS
	mkdir -p out-refreshed/$(SNAP)
	OBS_SNAPSHOT=raw/$(SNAP) OBS_OUT=out-refreshed/$(SNAP) $(PY) pipeline/extract.py
	OBS_OUT=out-refreshed/$(SNAP) $(PY) pipeline/classify.py
	OBS_SNAPSHOT=raw/$(SNAP) OBS_OUT=out-refreshed/$(SNAP) $(PY) pipeline/metrics.py
	$(PY) pipeline/snapdiff.py raw/snapshot raw/$(SNAP) out-refreshed/$(SNAP)/snapshot-diff.json
	OBS_OUT=out-refreshed/$(SNAP) OBS_REPORT=out-refreshed/$(SNAP)/REPORT.md $(PY) pipeline/report.py
	$(PY) pipeline/stamp-numbers.py out-refreshed/$(SNAP)/metrics.json out-refreshed/$(SNAP)/REPORT.md --write >/dev/null
	@echo "refreshed build: out-refreshed/$(SNAP)/REPORT.md"

.PHONY: all verify-snapshot checksums clean check-determinism refresh refreshed
.FORCE:

# Review-Burden Benchmark v0 (bench/): offline from field/census/*.jsonl; scores baselines and checks the leak canary
bench: field/REPORT-CENSUS.md
	nice -n 19 $(PY) bench/build.py
	nice -n 19 $(PY) bench/baselines.py
	nice -n 19 $(PY) bench/score.py --selftest
	$(PY) bench/describe.py
	cd bench && sha256sum data/*.jsonl data/manifest.json $$(ls preds/*.jsonl | grep -v _leak_selftest) results.json LEADERBOARD.md DESCRIPTIVES.md > BENCH-SHA256SUMS
.PHONY: bench

# shareable copy without private provenance; fails on any private pattern (see PRIVACY.md)
public: all
	@test -n "$(HAVE_RAW)" || { echo "needs the raw pages (see FETCH.md)"; exit 1; }
	$(PY) pipeline/export_public.py
.PHONY: public
