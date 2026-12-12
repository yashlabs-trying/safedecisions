# Phase 5 CP-SAT Comparison

## Configuration

* OR-Tools `9.15.6755`, CP-SAT, one worker, 10 s cap.
* Direct assignment formulation: one Boolean per allowed workload-slot pair, each
  workload exactly one slot, each slot at most one workload.
* Dependencies are sequence constraints; a topological order is emitted for replay.
* Infeasible status is global for the static assignment model (no finite action horizon
  is imposed on the assignment variables).

## Results (42 tasks)

| Metric | Product A* | CP-SAT |
|---|---:|---:|
| Feasible solved | 11/33 | **33/33** |
| Infeasible proved | 0/9 | **9/9** |
| Status | timeouts/budget/exhaustion | OPTIMAL / INFEASIBLE |
| Native operations | 100 | 470 |
| Model build | — | <0.001 s |
| Solve | — | 0.574 s total |
| Wall | 296.6 s | **0.574 s** |
| Invalid plans | 0 | 0 |

The product planner timed out on 16-24 workload tasks. CP-SAT solved the same tasks in
milliseconds and proved every infeasible case. This is the strongest Phase 5 competitor
win.

## Scaling

| Workloads | Product A* | CP-SAT |
|---:|---|---|
| 8 | solved, 0.04 s | OPTIMAL, 0.006 s |
| 10 | solved, 0.15 s | OPTIMAL, 0.004 s |
| 12 | solved, 0.57 s | OPTIMAL, 0.005 s |
| 16 | **timeout 8 s** | OPTIMAL, 0.007 s |
| 20 | timeout | OPTIMAL, 0.012 s |
| 24 | timeout | OPTIMAL, 0.024 s |
| 32 | timeout | OPTIMAL, 0.042 s |
| 50 | timeout | OPTIMAL, 0.14 s |
| 100 | timeout | OPTIMAL, 1.69 s |
| 250 | timeout | OPTIMAL, 6.35 s |
| 500 | not run | **UNKNOWN at 10 s** |
| 1000 | not run | **UNKNOWN at 10 s** |

Product breaking point: **16 workloads** (8 s timeout). CP-SAT breaking point in this
pass: **500 workloads** under a 10 s solve cap (status UNKNOWN, not infeasible).

## Strengths

* Exact feasibility and infeasibility.
* Excellent scaling to 250 workloads with a trivial model build.
* No model tokens or API cost.
* Natural resource/packing formulation.

## Faults / costs

* Encoder is still specific to this assignment abstraction, not a general SQLite/Git
  compiler.
* At 500+ workloads, the monolithic Boolean model exceeds the 10 s cap; decomposition
  or a matching-specific algorithm is needed.
* Model construction time was below timer resolution here; larger entities were not
  characterized separately.
* No real processes, ports, memory enforcement, or trigger semantics.

## Verdict

CP-SAT is **strictly better than the product on the assignment suite**: 33/33 vs 11/33,
9/9 infeasibility proofs, and 0.574 s vs 296.6 s. The product must adopt a decomposition
or CP-SAT backend for this class.
