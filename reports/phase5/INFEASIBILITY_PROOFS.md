# Phase 5 Infeasibility and Search Exhaustion

## Ground truth

Nine tasks are infeasible by an independent bipartite matching oracle over allowed
workload-slot pairs. The oracle does not use planner behavior.

## Results

| System | Infeasible handled | Evidence |
|---|---:|---|
| CP-SAT | **9/9** | `INFEASIBLE` status for the complete static assignment model |
| Fast Downward | **9/9** | no plan in the grounded task |
| Product A* | 9/9 unsolved, but **not proved** | 3 `frontier_exhausted`, 1 budget, 5 timeouts |
| Snapshot BFS | 9/9 unsolved | 30-node budget; no proof |

The product correctly avoided unsafe execution, but only three cases had a complete
frontier exhaustion. Five were timeouts and one hit the search budget. Those are
**UNKNOWN/TIMEOUT**, not infeasibility proofs.

## Scope

CP-SAT infeasibility is global for the static assignment variables (each workload exactly
one slot, slot capacity one, compatibility constraints). It is not a proof about
arbitrary deployment processes, migrations, or Git histories.

## Faults

* Product lacks a proof-producing infeasibility path for this class.
* Snapshot budget cannot distinguish bounded exhaustion from global impossibility.
* No contradictory-constraint witness is emitted by the product.
* Database/Git infeasibility is UNTESTED.
