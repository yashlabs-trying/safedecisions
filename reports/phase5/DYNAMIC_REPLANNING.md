# Phase 5 Dynamic Replanning

## Event model

Dynamic tasks remove one slot after the task is defined. The replanning wrapper calls
each planner on the post-event specification from a clean initial state. This measures
external restart/replanning, **not** in-place recovery with preserved assignments.

## Results (8 dynamic tasks)

| System | Replan success | Notes |
|---|---:|---|
| Product A* | **1/8** | 7 timeouts at 10 s |
| CP-SAT | **8/8** | all OPTIMAL; 0.005-0.020 s each |
| Snapshot BFS | **0/8** | 30-node budget; 2,449-10,869 ops |

## Interpretation

The event invalidates enough assignments that the product's search explodes; CP-SAT
reassigns immediately. Snapshot BFS is budget-bound. Dynamic replanning therefore
inherits the same breaking point as static assignment: the product lacks a scalable
assignment solver.

## Faults / limits

* No in-place state preservation; this is clean-state replanning.
* No real concurrent drift, process shutdown, stale receipt, or filesystem event.
* Only one event type (remove slot), deterministic.
* No monitoring/refresh overhead measured.
* Dynamic DB/Git/cross-system tasks are **UNTESTED**.
