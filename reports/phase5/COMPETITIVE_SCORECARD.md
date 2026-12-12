# Phase 5 Competitive Scorecard

## Assignment suite (42 tasks, 33 feasible, 9 infeasible)

| System | Feasible solved | Infeasible proved | Invalid plans | Wall | Tokens | Verdict |
|---|---:|---:|---:|---:|---:|---|
| Product A* | 11/33 | 0/9 | 0 | 296.6 s | 0 | **loses** |
| Fast Downward | **33/33** | 9/9 unsolved | 0 | 125.0 s | 0 | **wins** |
| CP-SAT | **33/33** | **9/9** | 0 | **0.574 s** | 0 | **Pareto winner** |
| Snapshot BFS (30 nodes) | 0/33 | 9/9 unsolved | 0 | n/i | 0 | loses |

## Scaling

| System | First failure |
|---|---|
| Product A* | **16 workloads** (8 s timeout) |
| CP-SAT | **500 workloads** (10 s UNKNOWN) |
| Fast Downward | not found at 24 workloads (not tested beyond) |

## Dynamic (8 tasks)

| System | Replan success |
|---|---:|
| Product A* | 1/8 |
| CP-SAT | **8/8** |
| Snapshot | 0/8 |

## Domain coverage

| Required environment | Status |
|---|---|
| Distributed deployment processes | **NOT IMPLEMENTED**; assignment model only |
| Complex SQLite | **NOT IMPLEMENTED** |
| Complex Git | **NOT IMPLEMENTED** |
| Resource optimization | assignment abstraction; no real processes |
| Cross-system recovery | **NOT IMPLEMENTED** |
| Adversarial dynamic | slot-removal replan only |

## Pareto frontier

On the implemented assignment suite, **CP-SAT** is the Pareto winner across
correctness, infeasibility proof, latency, and model cost. Fast Downward is second.
The product is not on the frontier. Snapshot BFS is dominated.

This scorecard is restricted to one abstraction. It is not an overall product score and
does not evaluate the unbuilt environments.
