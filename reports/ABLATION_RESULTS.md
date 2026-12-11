# Ablation Results

The engine was not built with runtime feature toggles, so the honest ablations are
structural: reference vs incremental execution, local vs globally coupled model,
and mutation size. All data from `reports/raw_bench.json`.

## 1. Incremental execution on/off (local workload)

"Off" = `ReferenceExecutor` (full recomputation of every rule over every object).
"On" = `IncrementalExecutor` (dirty-slot propagation).

| n | mutated | reference µs | incremental µs | speedup | changed slots |
|---:|---:|---:|---:|---:|---:|
| 100 | 1 | 8.6 | 0.9 | **9.2×** | ~1–4 |
| 100 | 10 | 9.1 | 3.3 | 2.8× | ~10–13 |
| 100 | 100 | 14.7 | 23.1 | **0.64×** | ~100 |
| 1,000 | 1 | 86.2 | 12.9 | **6.7×** | ~1–4 |
| 1,000 | 100 | 81.3 | 26.3 | 3.1× | ~100 |
| 10,000 | 1 | 728.6 | 51.7 | **14.1×** | ~1–4 |
| 10,000 | 100 | 765.5 | 73.6 | 10.4× | ~100 |

Conclusion: incremental execution is the **single largest optimization** for sparse
local change, and it is a net **regression** at ~100% mutation on a small state.

## 2. Global coupling on/off

Adding one global aggregate rule (`total = sum(headroom)`) and using it as the reward
forces O(n) work every step.

| n | mutated | local speedup | global speedup |
|---:|---:|---:|---:|
| 100 | 1 | 9.2× | 2.17× |
| 1,000 | 1 | 6.7× | 2.17× |
| 10,000 | 1 | 14.1× | 2.21× |
| 10,000 | 100 | 10.4× | 2.16× |

Conclusion: **global aggregation is the dominant ceiling.** Incremental dependency
tracking is correct but cannot avoid recomputing a global sum in this implementation.

## 3. Mutation size (fraction of state affected)

Using the local workload at n=10,000:

| Mutated | Fraction | Speedup |
|---:|---:|---:|
| 1 | 0.01% | 14.1× |
| 10 | 0.1% | 13.1× |
| 100 | 1% | 10.4× |

At n=100:

| Mutated | Fraction | Speedup |
|---:|---:|---:|
| 1 | 1% | 9.2× |
| 10 | 10% | 2.8× |
| 100 | 100% | 0.64× |

The crossover is between ~10% and ~100% of state at this size, and it is a function
of per-transition fixed overhead (dirty bitmaps, rule trigger scans) versus the cost
of recomputation.

## 4. Copy-on-write branching vs full copy

| n | fork | full copy | benefit |
|---:|---:|---:|---:|
| 100 | 0.08 µs | 0.11 µs | 1.4× |
| 1,000 | 0.87 µs | 1.92 µs | 2.2× |
| 10,000 | 6.66 µs | 18.4 µs | 2.8× |

Branch memory over 512 one-write branches: 78.5% saved at n=100, 97.7% at n=1,000,
99.6% at n=10,000. COW is the **second-largest optimization** and is what makes
thousands of counterfactual branches practical.

## 5. What was not ablated

* Transposition/dedup on/off (dedup is always on; no comparison).
* Hash maintenance on/off.
* Chunk size (fixed at 64; not swept).
* Search algorithms against each other at equal budgets (only correctness tests).
* Compiler constant folding / CSE (only constant folding is implemented; no ablation).

These are explicitly **not** claimed as measured wins.
