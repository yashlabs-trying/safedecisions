# Phase 2 Baseline

## Freeze point

| Item | Value |
|---|---|
| Repository | `https://github.com/yashlabs-trying/safedecisions` |
| Phase 1 commit | `a737b09` on `phase1/real-world-intelligence` |
| Phase 2 branch | `phase2/decision-intelligence` |
| Working tree at start | clean |
| Rust | 1.100.1 (WSL2 Ubuntu 26.04) |
| Core deps | `serde 1.0.230`, `serde_json 1.0.157` (unchanged) |
| Binary | 1,505,192 bytes (unchanged in Phase 2) |
| Rust source | 6,630 lines (unchanged in Phase 2) |
| Rust tests | 719 lines, 36 tests |
| Hardware | i5-1155G7 4C/8T, 16 GB (WSL2 7.6 GB) |

No Rust core file was modified in Phase 2. All new code is optional Python in
`scripts/` (fingerprints, receipts, routing, agent harness). The compiled engine is
byte-for-byte the Phase 1 binary.

## Reproduced baseline

* 36 tests pass (including 900,000 differential transitions).
* 100 generated graph tasks: 88 verified, 12 exhaustive no-plan, 0 false SAFE.
* SQLite (40): 25 safe successes, 10 no-plan, 5 UNKNOWN, fidelity 1,575/1,575 success,
  224/224 state (held-out 630/630, 91/91).
* Git (40): 35 safe successes, 5 no-plan, fidelity 1,080/1,080 success, 880/880 state
  (held-out 432/432, 352/352).
* Phase 1 unit costs: SQLite model step 17.6 µs vs native 6.2 µs; Git model step
  0.55 µs vs commit 20.5 ms / merge 54.9 ms; compiles 1.87 ms / 0.36 ms.
* Sparse 10k: 98k–112k transitions/s; integer aggregate 111k/s; dense n=100/100
  0.87× reference; fork 0.08–8.6 µs.

Raw: `reports/phase2/raw/baseline_sqlite.json`,
`baseline_git.json`, plus Phase 1 raw under `reports/phase1/raw/`.

## Reconciliation

The Phase 1 aggregate fidelity count (2,935) equals SQLite task fidelity (1,575) +
SQLite multi-state learning dataset (280) + Git (1,080) = 2,935. Domain reports split
these sources explicitly; no discrepancy was found. The 225 UNKNOWNs are the five
trigger tasks × 45 sampled actions.

## Phase 2 measurement policy

Small-state wall-clock timings on this laptop vary up to ~2×. Phase 2 reports use
back-to-back medians and per-condition totals; no single run is used to claim a
regression or improvement. Agent generation is dominated by CPU inference (~30 min for
19 tasks × 4 conditions), not by the simulator.
