# Phase 5 Snapshot Comparison

## Configuration

* Independent native-state BFS: each node owns a copied assignment state; transitions
  are executed by the native checker.
* Node budget: 30 expanded nodes per task, matching the Phase 4 snapshot budget.
* Candidate actions: every unassigned workload, allowed unused slot, dependencies met.
* No simulator predictions are used to prune or rank nodes.

## Results (42 tasks)

| Metric | Product A* | Snapshot BFS |
|---|---:|---:|
| Solved | **11/33 feasible** | **0/33 feasible** |
| Infeasible correctly unsolved | 9/9 | 9/9 |
| Expanded nodes | — | 1,260 (30 cap × 42) |
| Generated native transitions | 100 | 110,889 |
| Invalid plans | 0 | 0 |
| Timeouts | 20 feasible | no per-task timeout |

Snapshot BFS exhausted its 30-node budget on every feasible task. At 8 workloads it
already spends ~476 native transition attempts; at 20 workloads ~10,000. It cannot
reach a complete assignment before the budget.

## Interpretation

This is a **budgeted baseline**, not a claim that real-state search is useless. With a
matching-aware heuristic or a much larger budget it could solve these tasks. The
measured result is that the expensive real-state baseline is far worse than CP-SAT or
Fast Downward on this representation, and worse than the product on the tasks the
product does solve.

## Faults / limits

* No wall-time instrumentation was captured for every snapshot row; native operations
  and nodes are the reliable measures.
* 30-node budget is deliberately small; a larger budget is untested.
* No real filesystem/Git/DB snapshots in Phase 5; this is an assignment state copy.
* No heuristic search or decomposition was given to snapshot search.
