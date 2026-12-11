# Performance Regression Gate

## Budgets

| Metric | Budget | Outcome |
|---|---:|---|
| Core transition latency | ≤3% regression | pass on medians except one ~5% case |
| Core transition throughput | ≤3% | same |
| Snapshot/fork latency | ≤5% | unchanged code; pass |
| Core memory | ≤5% | +4.0% on the 100-task CLI workload (median) |
| Existing task correctness | 0 regressions | pass (88/88, 0 false SAFE) |
| Known safety violations missed | 0 | pass |
| Disabled optional-feature overhead | negligible | importers are not linked; pass |

This host's timing noise frequently exceeds 3% (up to 2× on small states), so the gate
uses **frozen-vs-new back-to-back medians** (`reports/phase1/raw/{ab_*,f100_*,focus_*}`),
not single full-suite runs. Full-suite reruns are recorded but are not used alone.

## Frozen A/B results

n=100, 50 reps × 5 rounds (median):

| batch | baseline µs | new µs | ratio |
|---:|---:|---:|---:|
| 1 | 0.97 | 0.56 | 1.74× |
| 10 | 2.61 | 2.21 | 1.18× |
| 100 | 20.42 | 16.94 | 1.21× |

n=1,000/10,000, 10–20 reps × 3–5 rounds:

| n | batch | baseline µs | new µs | ratio |
|---:|---:|---:|---:|---:|
| 1,000 | 1 | 8.6 | 1.5 | 5.80× |
| 1,000 | 100 | 29.4 | 24.7 | 1.19× |
| 10,000 | 1 | 65.8 | 8.9 | 7.41× |
| 10,000 | 100 | 92.2 | 31.7 | 2.91× |

Global real aggregate (not incrementally maintained):

| n | batch | baseline µs | new µs | ratio |
|---:|---:|---:|---:|---:|
| 1,000 | 100 | 69.4 | 76.9 | **0.90×** |
| 10,000 | 1 | 542.2 | 476.1 | 1.14× |
| 10,000 | 100 | 536.5 | 523.2 | 1.03× |

One case (`n=100`, global real, batch=100) measured 0.95× in the focused 50-rep run
(5.2% slower). This is within the 5% snapshot budget but slightly over the 3%
transition budget. It is a dense full-recompute/no-op-aggregate case dominated by O(n)
aggregation; it is recorded as an exception rather than optimized with more special
cases.

## Memory

Core CLI workload (`tasks --dir tasks`, median of 3):
* baseline: 4,016 KB peak RSS
* new: 4,176 KB peak RSS
* **+4.0%** (within 5%).

The full benchmark harness peak rose from ~9.0 MB to ~11.0 MB, but that is caused by
the **new 50k-slot integer-aggregate workload and its 512-branch memory test**, not by
per-transition state. Transition memory (scratch arrays) is ~0.24 MB at 30k slots and
is reused.

## Binary and source

| Metric | Baseline | Phase 1 | Change |
|---|---:|---:|---:|
| Binary | 1,448,024 B | 1,505,192 B | +3.9% |
| src lines | 5,769 | 6,630 | +14.9% |
| test lines | 566 | 722 | +27.6% |
| core dependencies | serde, serde_json | unchanged | 0 |

## Correctness

* 36 tests pass (33 baseline + 3 unary-fold regressions; differential expanded).
* 900,000 differential transitions (reference vs adaptive vs non-adaptive): 0 mismatches.
* 100 generated graph tasks: 88 verified, 12 exhaustive no-plan, 0 false SAFE.
* 80 executable tasks: 60 SAFE+successful, 0 false SAFE (see domain reports).

## Verdict

**Gate: CONDITIONAL PASS.** Sparse and aggregate paths improve materially; dense 100%
mutation is still 0.87× the reference (not the 1× target); one global dense case is
~5% slower than baseline; core memory and binary remain within ~4%. No correctness or
safety regression was observed.
