# Remaining Bottlenecks (Ranked)

1. **Global aggregates / global invariants / global reward are O(n) per step.**
   Measured: incremental speedup collapses from 14.1× (local) to ~2.2× (global) at
   10k entities. *Fix:* incrementally maintained sum/count/min/max with inverse
   deltas where exact, recomputation otherwise; or partitioned invariants.

2. **Per-transition O(slots) dirty-bitmap allocation.** `Vec<bool>` of size slots and
   vars is allocated on every `step`. *Fix:* reusable scratch buffers or epoch
   counters per executor/thread.

3. **O(rules × n) trigger scanning for `foreach` rules.** Each per-object rule scans
   its range to test dirty slots. *Fix:* maintain a dirty-slot → dependent-rule-slot
   index.

4. **Incremental regresses at high mutation fractions.** 0.64× at 100/100 entities.
   *Fix:* adaptive threshold that falls back to the reference executor when the
   dirty fraction is high.

5. **Fork cost O(chunks) and per-fork `Vec<Arc>` allocation.** *Fix:* persistent
   tree/radix state or chunk-level branch overlays; only if branching benchmarks
   demand it (currently sub-10 µs at 10k).

6. **Single-threaded search/verification.** Root-level parallelism, shared
   transposition tables, and per-worker scratch are unimplemented. No scaling claim.
   *Fix:* deterministic root-parallel BFS with ordered result collection.

7. **Model expressiveness.** One entity axis, no relational fluents, no stochastic or
   continuous transitions, no unknown values. This blocks realistic RDDL domains and
   most infrastructure models. *Fix:* relational grounding and a stochastic layer
   only after deterministic semantics stay validated.

8. **No importers / fidelity / drift / receipts.** Blocks any production use.
   *Fix:* deterministic Kubernetes/OpenAPI/Terraform/SQL/IAM subset importers with
   provenance; observation ingestion; receipt invalidation on drift.

9. **MCTS is weak on sparse goals.** Random rollouts rarely reach exact goals.
   *Fix:* goal-directed rollout policy or replace with best-first under budgets.

10. **No memory quota for search/transposition tables.** Only expansion budgets.
    *Fix:* byte-budgeted eviction.

11. **Parser/expression language limits** (no functions beyond a small set, no
    multi-axis indexing). *Fix:* only as validated by real models.

## Not bottlenecks (measured)

* Compilation time (tens of ms) — amortized quickly.
* State cloning in the reference (≈1 µs grounded dict copy upstream; chunked fork
  here) — dominated by rule evaluation in all measured cases.
* Invariant evaluation on the benchmark domains (they have O(1) invariants) — not
  representative of dense global invariants, which are bottleneck #1.
