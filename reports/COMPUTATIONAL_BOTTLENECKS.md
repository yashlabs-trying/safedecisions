# Computational Bottlenecks — Verified and Measured

Each hypothesis was checked against source, and where possible measured. "Measured"
means captured in `reports/raw_upstream/*.json` or `reports/raw_bench.json`.
We did **not** run a line profiler on upstream; component timings below are
end-to-end stopwatch measurements around documented functions, so attributions are
evidence-backed but not instruction-level.

## A. Upstream execution bottlenecks

### A1. Repeated Python expression-tree interpretation — **CONFIRMED**
`_sample_expr` is a recursive string-tag dispatch chain
(`simulator.py:570-599`), re-walked for every CPF on every transition. There is no
bytecode. Measured consequence: 0.15 ms/step (SysAdmin, 2,652 grounded values),
0.42 ms/step (Wildfire), 1.53 ms/step (Traffic). Our compiled `CExpr` executor
reaches ~19k transitions/s at 10k entities and >1M/s at 100 entities on a
comparable synthetic family.

### A2. Dynamic dispatch / type checks — **CONFIRMED**
* Dispatch by `etype` string and `op` string (570-599, 646-686).
* `_check_type` invoked for every CPF and every constraint (`simulator.py:198-210`,
  `_check_op` 221-228, `_check_bounds` 248-254).
* Cost grows with CPF count and evaluation frequency. Our compiler resolves types
  and operators statically; runtime performs no string dispatch.

### A3. Dictionary lookups and intermediate arrays — **CONFIRMED**
`subs` is a dict keyed by variable name (`simulator.py:169, 483-508`). Each CPF
allocation produces new numpy arrays flagged non-writeable (496-498), so every
transition allocates temporaries proportional to grounded CPF size. Our executor
stores values in a flat slot vector/chunked state and evaluates `CExpr` without
string-keyed lookups.

### A4. Full recomputation of every CPF — **CONFIRMED**
`step` iterates all CPFs in level order every time (486-498). A `reboot` of one
computer still evaluates the full `running'` tensor and the `CONNECTED` summation.
There is no dirty tracking. This is the core opportunity exploited by
`IncrementalExecutor`.

### A5. Dense representation of sparse relations — **CONFIRMED**
`CONNECTED(computer, computer)` in SysAdmin instance 10 grounds to a 50×50 bool
array (2500 of the 2652 grounded values) although the topology is sparse. numpy
reductions over the dense array are paid every transition.

### A6. Vectorized conditional with unevaluated-arm semantics — **CONFIRMED (partial)**
`_sample_if` short-circuits only when all predicate elements are equal; mixed
batches evaluate both arms then select (`simulator.py:966-987`). This is both a
semantic risk (untaken-arm errors, issue #238) and wasted work.

### A7. State cloning / branching — **CONFIRMED (structural)**
There is no copy-on-write state. `RDDLEnv.step` exposes `self.state` as a dict copy
(`simulator.py:184-186`); branch-and-bound requires whole-state copying and has no
snapshot API. Our chunked COW state forks 10k-entity states in ~7 µs and shares
99.6% of branch memory in the measured workload.

### A8. Planner/verification outside the engine — **CONFIRMED**
pyRDDLGym exposes Gym-like `reset/step` and emits logs; search lives in separate
projects (PROST, JaxPlan, Gurobi). There is no built-in pre-execution verdict API
with SAFE/UNSAFE/UNKNOWN or counterexample traces.

## B. Hypotheses that did **not** hold, or are conditional

| Hypothesis | Verdict | Evidence |
|---|---|---|
| "Compilation is the bottleneck" | **NO** | Compile is 29–36 ms; steady-state steps are 0.15–1.53 ms each. Compilation is amortized after tens/hundreds of steps. |
| "State cloning dominates" | **NO (upstream)** | Grounded dict copy is ~1 µs; CPF sampling is 150–1500 µs. Cloning dominates only if a planner snapshots full RDDL states outside the simulator, which we did not measure upstream. |
| "Invariant checking dominates" | **NO for these instances** | These MDP domains declare no invariants; cost ~0. For domains with dense invariants it would be O(n) per step. |
| "More parallelism always helps" | **NOT ASSUMED** | Core is single-threaded and deterministic; no parallel speedup is claimed. |
| "Incremental is always faster" | **NO — measured break-even** | At 100 entities with all 100 affected, incremental is 0.64× (slower). See below. |

## C. SafeDecisions: measured break-even and scaling

From `reports/raw_bench.json` (WSL2, release, 5 reps):

| Entities | Affected | Ref µs/step | Inc µs/step | Speedup |
|---:|---:|---:|---:|---:|
| 100 | 1 | 8.6 | 0.9 | 9.2× |
| 100 | 10 | 9.1 | 3.3 | 2.8× |
| 100 | 100 | 14.7 | 23.1 | **0.64×** |
| 1,000 | 1 | 86.2 | 12.9 | 6.7× |
| 1,000 | 100 | 81.3 | 26.3 | 3.1× |
| 10,000 | 1 | 728.6 | 51.7 | 14.1× |
| 10,000 | 100 | 765.5 | 73.6 | 10.4× |

With a **global aggregate rule + global reward** (every step pays O(n)):

| Entities | Affected | Speedup |
|---:|---:|---:|
| 1,000 | 1 | 2.17× |
| 10,000 | 1 | 2.21× |

### Root causes of the remaining ceiling

1. **Global aggregation/reward/invariant** — necessarily O(n) unless aggregates are
   maintained incrementally. This is the dominant limiter in the "global" suite.
2. **Dirty bitmaps** — allocated per transition (`Vec<bool>` of size slots and
   vars). At 10k entities this is ~10k bools plus 7 rule slots; it shows up as a
   fixed ~30–50 µs floor.
3. **ForEach rule trigger scanning** — each per-entity rule scans its objects to
   test dirty slots. With many independent rules the scan cost is O(rules × n) in
   the worst case unless a dirty-slot → rule index is maintained.
4. **State chunk copying** — a mutation can copy a 64-value chunk; measured fork
   cost grows with chunk count (~7 µs at 10k entities).
5. **Hash maintenance** — O(1) per write, but writes go through `Arc::make_mut`.

## D. Decision-making limitations observed

* No modeling of *unknown* actions: unknown actions simply behave as ordinary
  modeled actions. SafeDecisions addresses this with `unmodeled` flags and
  `UNKNOWN` verdicts, but automatic detection of "this action is not in the model"
  is a caller responsibility.
* No drift detection or state-freshness checking yet; receipts are designed but not
  implemented.
* Search is bounded by horizon and expansion budget; MCTS on sparse goals is weak
  (documented in `SEARCH_EVALUATION.md`).
