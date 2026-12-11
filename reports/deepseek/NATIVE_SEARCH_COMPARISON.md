# Native Search Comparison

## Status: NOT RUN in this resumed experiment

Condition G (conventional native BFS/uniform-cost search with snapshots/rollback) was
not implemented or run. Therefore no claim is made that graph simulation is cheaper
than native search.

## What exists

* Phase 2 one-step greedy baseline: Qwen 20/40 SQLite tasks and 10/40 Git tasks; this
  is not a complete native search baseline.
* Deterministic model planner F: 16/19 on the frozen suite (structured input).
* Native unit costs: SQLite action ~6.2 µs; Git commit ~20.5 ms; merge ~54.9 ms.

## What would be required

* Native state snapshot/restore (SQLite backup; Git worktree copy or ref-based
  checkpoint).
* BFS/UCS over the same structured goals, action semantics, constraints, and search
  budget as F.
* Count native operations, wall time, memory, and plan optimality.
* Paired comparison against F and D.

Until then, the simulation-economics hypothesis (H5) remains **INCONCLUSIVE**.
