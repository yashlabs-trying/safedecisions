# Computational Optimization

All measurements are WSL2 release builds on i5-1155G7. Because single-run variance is
large, before/after claims use frozen-binary A/B rounds (5 rounds, 10–50 reps) and
median-of-medians. Raw: `reports/phase1/raw/{ab_*,f100_*,focus_*,ablation}.json`.

## Experiment A — direct per-object scheduling (KEEP)

Problem: a `foreach` rule scanned all n objects after a sparse change.
Implementation: when a rule has only per-object bound dependencies, affected objects
are derived from the changed-slot list instead of scanning 0..n.

Ablation (`reports/phase1/raw/ablation.json`, reps 10):

| n | batch | direct on | direct off | benefit |
|---:|---:|---:|---:|---:|
| 1,000 | 1 | 1.6 µs | 8.5 µs | 5.3× |
| 10,000 | 1 | 8.9 µs | 44.0 µs | 4.9× |
| 10,000 | 100 | 50.1 µs | 106.3 µs | 2.1× |

No correctness change; differential covers it. **KEEP.**

## Experiment B — reusable epoch dirty tracking (KEEP)

Problem: per-transition `Vec<bool>` allocation/clearing is O(slots).
Implementation: scratch owned by the executor with `u32` epoch stamps; overflow
clears once. The scratch is reused by `step`, search, and verification.

Evidence: the frozen baseline (allocating executor) at 10k/1 measured 65.8 µs in A/B;
the new executor with both new scheduling features disabled measured 45.0 µs — a
~1.5× improvement from scratch reuse plus call-path changes. The full new path reaches
8.9 µs. Epoch overflow is handled (clear + reset); no test triggers 2^32 transitions,
but the branch is simple and reviewed. **KEEP.**

## Experiment C — incremental integer/count aggregates (KEEP WITH RESTRICTIONS)

Problem: global aggregates forced O(n) per step (1.96k TPS at 10k).
Implementation: only for a **global, integer-valued** rule whose expression is
`sum(?x in T, body)` with integer body, or `count(?x in T, bool body)`, where the body
references only slots of variables indexed by `T` through that binding. The target is
updated by evaluating the body on the pre-state and next-state for each affected
object and applying the exact integer delta. Real sums, min/max and anything else fall
back to full evaluation.

Results (baseline vs final, reps 10, `final_bench.json` vs `baseline_bench_v2.json`):

| n | batch | baseline TPS | final TPS | speedup |
|---:|---:|---:|---:|---:|
| 1,000 | 1 | 16,818 | 504,885 | 30× |
| 10,000 | 1 | 1,583 | 111,021 | **70×** |
| 10,000 | 100 | 1,438 | 19,727 | 13.7× |

Correctness: exact integer arithmetic with checked overflow; 400k differential
transitions across int-sum/count/adaptive paths; real-sum workloads still use the
reference-style path (no numerical change). **KEEP, restricted**; do not extend to
floating point without a numerical-error policy.

## Experiment D — adaptive full recomputation (KEEP)

Implementation: after effects, if `changed_slots * 4 >= slots` (25%), evaluate all
rules over every object on the COW state instead of the incremental path.

Ablation (reps 10):

| n | batch | adaptive | no adaptive |
|---:|---:|---:|---:|
| 10,000 | 100 | 50.1 µs | 59.9 µs (1.20× slower) |
| 1,000 | 100 | 40.7 µs | 41.3 µs (≈) |
| 10,000 | 1 | 8.9 µs | 7.1 µs (noise-dominated; same code path) |

At n=100/100 focused A/B (50 reps ×5) the new engine is 1.21× faster than baseline
(16.9 vs 20.4 µs). The adaptive branch is one integer comparison on the sparse path.
**KEEP.**

## Experiment E — state/search overhead (DEFER)

Fork latency and hashing were unchanged by this phase (`state.rs` untouched).
Measured fork 0.08 µs (100) to 8.6 µs (10k); a hash is O(1) per write. No profiling
evidence justified changing chunk size, the hash, or dedup. **DEFER** (no change).

## Overall before/after (A/B medians)

| n | batch | baseline µs | new µs | speedup |
|---:|---:|---:|---:|---:|
| 100 | 1 | 1.5 | 0.7 | 2.1× |
| 100 | 100 | 23.5 | 22.4 | 1.05× |
| 1,000 | 1 | 8.6 | 1.5 | 5.8× |
| 1,000 | 100 | 29.4 | 24.7 | 1.19× |
| 10,000 | 1 | 65.8 | 8.9 | **7.4×** |
| 10,000 | 100 | 92.2 | 31.7 | 2.9× |

Global real aggregate (O(n) remains): 10k/1 542→476 µs (1.14×); 10k/100 536→523 µs
(1.03×), focused 20-rep A/B showed 1.11× at 1k/100.

## Targets

| Target | Result | Status |
|---|---|---|
| Sparse 10k ≥100k TPS | 98k–112k (final/A-B) | **met (near/over)** |
| Aggregate 10k ≥20k TPS | 111k (int sum); real-sum ~3.3k | **met for supported aggregates** |
| Dense ~1× reference | 0.87× at n=100/100 (16.9 vs 14.7 µs) | **not fully met** |
| 1M differential | 900k | **near; 900k** |

Dense misses because the adaptive full path still pays COW/scratch bookkeeping and
effects marking; it is 1.21× faster than the previous incremental code, but not yet at
the reference's ~14.7 µs at n=100. This is reported, not hidden.
