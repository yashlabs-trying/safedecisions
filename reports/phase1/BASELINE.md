# Phase 1 Baseline

## Freeze point

| Item | Value |
|---|---|
| Repository | `https://github.com/yashlabs-trying/safedecisions` |
| Baseline commit | `a90c012` (main) |
| Phase 1 branch | `phase1/real-world-intelligence` |
| Baseline worktree | `C:\Users\yashs\safedecisions-baseline` (detached at `a90c012`) |
| Uncommitted work at start | none |
| Rust | 1.100.1 (windows-msvc) / 1.100.1 (WSL2 Ubuntu 26.04) |
| Build | `--release`, thin LTO, 1 codegen unit |
| Core dependencies | `serde 1.0.230`, `serde_json 1.0.157` (no new core deps in Phase 1) |
| Binary size | 1,448,024 bytes |
| Source lines (src) | 5,769 |
| Test lines | 566 |
| Hardware | Intel i5-1155G7, 4C/8T, 16 GB (WSL2 VM 7.6 GB) |

**Execution constraint:** Windows Smart App Control blocks unsigned locally compiled
executables, so all builds, tests, and measurements run inside WSL2 Ubuntu. The binary
is a normal Linux ELF with only libc/libm/libgcc dependencies.

## Baseline tests

`cargo test --release` at `a90c012`: **33 tests passing**:
8 adversarial, 5 COW, 5 differential (100k transitions), 6 search, 9 verification.

## Baseline performance (reproduced, `reports/phase1/raw/baseline_bench.json`)

Synthetic per-entity workload; reference full recompute vs incremental.

| n | batch | ref µs | inc µs | speedup | inc TPS | fork µs | branch mem saved |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 1 | 8.6 | 0.9 | 9.2× | 1,073,511 | 0.08 | 78.5% |
| 100 | 100 | 14.7 | 23.1 | 0.64× | 43,301 | 0.09 | 78.5% |
| 1,000 | 1 | 86.2 | 12.9 | 6.7× | 77,770 | 0.87 | 97.7% |
| 1,000 | 100 | 81.3 | 26.3 | 3.1× | 38,090 | 1.02 | 97.7% |
| 10,000 | 1 | 728.6 | 51.7 | 14.1× | 19,348 | 6.66 | 99.6% |
| 10,000 | 100 | 765.5 | 73.6 | 10.4× | 13,587 | 8.64 | 99.6% |

Global real aggregate (O(n) per step): 1,963 TPS at 10k/1; 2,040 at 10k/100.

Peak RSS: 9,376 KB for the full benchmark (includes 512-branch memory test).
Generated tasks: 100, 88 planned+verified, 12 exhaustive no-plan, 0 false SAFE.
Prior small-model evaluation (commit baseline): planner 27/30, one-step-sim 15/30,
unassisted 13/30, preconditions 7/30 (30 tasks, Qwen2.5-0.5B local CPU).

## Baseline artifacts

* `reports/phase1/raw/baseline_bench.json`
* `reports/phase1/raw/baseline_bench_time.txt` (peak RSS, wall time)
* `reports/phase1/raw/baseline_tasks.json`
* `reports/phase1/raw/baseline_bench_v2.json` (adds the int-aggregate workload
  before optimization; used for before/after comparisons)
* `reports/phase1/raw/ab_base_*.json`, `f100_base_*.json`, `focus_base_*.json`
  (frozen-binary A/B measurements)

## Measurement variability

This laptop exhibits high run-to-run variance (up to ~2× on small states). Therefore
all regression claims in this phase use **back-to-back A/B rounds of the frozen and
new binaries** with 5–50 repetitions and median-of-medians; single full-suite runs are
reported but are not used to accept or reject a change.
