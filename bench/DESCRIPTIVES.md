# RBB v0 descriptives

Canary: `RBB-CANARY 3f6c1e2a-9b7d-4c55-a1e8-0d2b6f94c7aa`. Real rows only (decoys excluded). Wilson 95% intervals.
Body-sampled tasks (T7, R) use the census comment sample: TauCeti and formal-conjectures a seeded random 1000
PRs each, mathlib4 every declared PR plus a seeded random 300 undeclared PRs. Read T7/R within a repo, not pooled.

## M30: landed within 30 days

| repo | declared | train <2026-08-01 | test ≥2026-08-01 |
|---|---|---|---|
| TauCeti | yes | 1316/1442 91.3% (89.7–92.6) | 12614/13287 94.9% (94.5–95.3) |
| TauCeti | no | 82/106 77.4% (68.5–84.3) | 3431/3723 92.2% (91.2–93.0) |
| formal-conjectures | yes | 175/1267 13.8% (12.0–15.8) | 536/893 60.0% (56.8–63.2) |
| formal-conjectures | no | 1302/1768 73.6% (71.5–75.6) | 614/1073 57.2% (54.2–60.2) |
| mathlib4 | yes | 612/1362 44.9% (42.3–47.6) | 258/768 33.6% (30.3–37.0) |
| mathlib4 | no | 9545/14542 65.6% (64.9–66.4) | 1125/2012 55.9% (53.7–58.1) |

## T7: first human comment within 7 days

| repo | declared | train <2026-08-01 | test ≥2026-08-01 |
|---|---|---|---|
| TauCeti | yes | 1/26 3.8% (0.7–18.9) | 12/457 2.6% (1.5–4.5) |
| TauCeti | no | 0/2 0.0% (0.0–65.8) | 9/170 5.3% (2.8–9.8) |
| formal-conjectures | yes | 31/228 13.6% (9.7–18.7) | 165/220 75.0% (68.9–80.3) |
| formal-conjectures | no | 211/304 69.4% (64.0–74.3) | 156/217 71.9% (65.6–77.4) |
| mathlib4 | yes | 889/1362 65.3% (62.7–67.8) | 525/980 53.6% (50.4–56.7) |
| mathlib4 | no | 152/233 65.2% (58.9–71.1) | 31/54 57.4% (44.2–69.7) |

## R: human review rounds (3 = 3 or more), mean

| repo | declared | train <2026-08-01 | test ≥2026-08-01 |
|---|---|---|---|
| TauCeti | yes | 0.04 (n=26) | 0.03 (n=465) |
| TauCeti | no | 0.00 (n=2) | 0.06 (n=171) |
| formal-conjectures | yes | 0.33 (n=223) | 1.15 (n=141) |
| formal-conjectures | no | 1.28 (n=298) | 0.99 (n=158) |
| mathlib4 | yes | 1.47 (n=1155) | 1.36 (n=618) |
| mathlib4 | no | 1.60 (n=213) | 1.40 (n=43) |

## Reviewer mix on body-sampled PRs (all splits)

| repo | human_unmarked | ai_rubric | ai_machine_other | ai_selflabelled |
|---|---|---|---|---|
| TauCeti | 38/3591 1.1% (0.8–1.4) | 2032/3591 56.6% (55.0–58.2) | 1516/3591 42.2% (40.6–43.8) | 5/3591 0.1% (0.1–0.3) |
| formal-conjectures | 2385/2394 99.6% (99.3–99.8) | 0/2394 0.0% (0.0–0.2) | 0/2394 0.0% (0.0–0.2) | 9/2394 0.4% (0.2–0.7) |
| mathlib4 | 13645/13724 99.4% (99.3–99.5) | 0/13724 0.0% (0.0–0.0) | 0/13724 0.0% (0.0–0.0) | 79/13724 0.6% (0.5–0.7) |
