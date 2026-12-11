# Local Benchmark Results

## Environment

| Item | Value |
|---|---|
| CPU | Intel Core i5-1155G7 (4C/8T) |
| Host RAM | 16 GB (WSL2 VM reports 7.6 GB) |
| OS | Windows 11 + WSL2 Ubuntu 26.04 |
| Rust | 1.100.1, `--release`, thin LTO, 1 codegen unit |
| Source | this repository, commit at time of run |
| Reps | 5 per case; per-case steps chosen as `clamp(2_000_000 / n, 50, 2000)` |
| Machine state | laptop, not isolated; run-to-run noise is visible (tens of percent) |

All engine numbers come from `reports/raw_bench.json`; task numbers from
`reports/raw_task_results.json`. Upstream numbers (Windows-native Python) are in
`reports/raw_upstream/` and `UPSTREAM_BENCHMARKS.md`.

## Workload

Synthetic per-entity model with `n` entities:

* mutable `load` (real), `slots` (int), derived `headroom = slots - load` per entity,
* one grounded action mutating `batch` entities per step,
* local variant: reward `headroom(s0)` (O(1));
* global variant: adds `total_headroom = sum(headroom)` and reward `total_headroom`
  (O(n) aggregate every step),
* invariant `slots(s0) >= 1` (O(1)).

This separates **sparse local change** from **globally coupled** workloads, as the
methodology requires.

## Local (no global aggregate)

| n | batch | ref µs/step | inc µs/step | Speedup | ref TPS | inc TPS | fork µs | copy µs | branch mem reduction |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 1 | 8.6 | 0.9 | **9.2×** | 116k | **1,073k** | 0.08 | 0.11 | 78.5% |
| 100 | 10 | 9.1 | 3.3 | 2.8× | 110k | 305k | 0.07 | 0.12 | 78.5% |
| 100 | 100 | 14.7 | 23.1 | **0.64×** | 68k | 43k | 0.09 | 0.13 | 78.5% |
| 1,000 | 1 | 86.2 | 12.9 | **6.7×** | 11.6k | 77.8k | 0.87 | 1.92 | 97.7% |
| 1,000 | 10 | 73.3 | 7.5 | **9.8×** | 13.6k | 133k | 0.76 | 1.48 | 97.7% |
| 1,000 | 100 | 81.3 | 26.3 | 3.1× | 12.3k | 38k | 1.02 | 1.99 | 97.7% |
| 10,000 | 1 | 728.6 | 51.7 | **14.1×** | 1.37k | **19.3k** | 6.66 | 18.4 | 99.6% |
| 10,000 | 10 | 769.5 | 58.9 | **13.1×** | 1.30k | 17.0k | 7.08 | 24.7 | 99.6% |
| 10,000 | 100 | 765.5 | 73.6 | **10.4×** | 1.31k | 13.6k | 8.64 | 22.2 | 99.6% |

## Global coupling (aggregate + global reward)

| n | batch | ref µs/step | inc µs/step | Speedup |
|---:|---:|---:|---:|---:|
| 100 | 1 | 10.3 | 4.8 | 2.17× |
| 100 | 100 | 18.4 | 25.4 | 0.72× |
| 1,000 | 1 | 103.2 | 47.5 | 2.17× |
| 1,000 | 100 | 109.2 | 66.1 | 1.65× |
| 10,000 | 1 | 1126.0 | 509.4 | 2.21× |
| 10,000 | 100 | 1058.3 | 490.3 | 2.16× |

The global aggregate rule forces a full O(n) recomputation each step, so incremental
execution converges to ~2.2× regardless of mutation size. This is the measured
answer to "when does incremental stop being beneficial": as soon as a global
quantity must be recomputed, the affected subgraph is effectively the whole graph.

## Branching and snapshots

| n | snapshot/fork | full state copy | memory reduction (512 one-write branches) |
|---:|---:|---:|---:|
| 100 | 0.08 µs | 0.11 µs | 78.5% |
| 1,000 | 0.87 µs | 1.92 µs | 97.7% |
| 10,000 | 6.66 µs | 18.4 µs | 99.6% |

* Snapshot creation is **sub-millisecond** at every tested size (max 8.6 µs).
* Branch memory reduction meets the 80% target at ≥1,000 entities; at 100 entities it
  measured 78.5%, slightly below target (chunk sharing has less to save when the whole
  state is only two chunks).

## Generated tasks (100)

```
tasks=100  planned=88  verified_safe=88  false_safe=0  unknown=0
no_plan_complete=12  no_plan_incomplete=0  mean_plan_length=1.40
```

All 88 plans were replayed independently with the reference executor and the goal was
re-checked. 12 tasks were exhaustively shown to have no plan within horizon.

## Targets vs results

| Target | Result | Status |
|---|---|---|
| 0 LLM tokens/transition | engine never calls a model | **met** |
| ≥10,000 transitions/s on suitable workloads | 19.3k at 10k entities, >1M small | **met** |
| 5–10× vs upstream on an equivalent workload | no semantically equivalent upstream domain was built | **not established** (vs own reference: 6.7–14.1×) |
| ≥5× sparse incremental over full recompute | 14.1× at 10k; 6.7× at 1k | **met on suitable workloads** |
| Snapshot sub-millisecond | 0.08–8.6 µs | **met** |
| ≥80% branch memory reduction | 78.5–99.6% | **met except at 100 entities (78.5%)** |
| 100,000 differential transitions | 100,000 | **met** |
| Zero missed invariants / false SAFE observed | 0 observed in tests + 100 tasks | **met (within scope)** |
| 100 local tasks / ≥30 difficult | 100 generated; 20 long-horizon + 10 no-safe-solution permission tasks | **partially met** (generated, not independently authored) |
| ≥30 real-model agent tasks | no local model available | **BLOCKED** |
| $0 paid infrastructure | used local hardware only | **met** |

## Honest interpretation

* The **local** suite demonstrates the core innovation: when a change is sparse and
  the objective/invariants are local, incremental execution is 6–14× faster with
  microsecond branching and large memory savings.
* The **global** suite demonstrates the ceiling: global aggregation keeps the engine
  at ~2× because it is genuinely O(n) per step in this implementation.
* The **break-even** at 100 affected entities (0.64×) means an adaptive fallback is
  justified future work; the benchmark was not tuned to hide it.
* No claim is made that these synthetic numbers transfer to pyRDDLGym domains; the
  model families and supported features differ.
