# Frozen Benchmark Protocol

## Suite

* 12 development tasks, generated from seeds 101-112.
* 30 sealed tasks, generated from seeds 5001-5030.
* Sealed difficulty: 10 hard, 10 very hard, 10 extreme.
* 33 feasible and 9 infeasible tasks, labeled by an independent bipartite matching
  oracle before planner evaluation.
* Manifest: `reports/phase5/raw/phase5_manifest.json`.
* Specs: `reports/phase5/specs/`.

## Conditions

| Condition | Status |
|---|---|
| Product planner (A*) | evaluated, 42 tasks, 10 s timeout |
| CP-SAT direct assignment | evaluated, 42 tasks |
| Fast Downward `lama-first` | evaluated, 42 tasks |
| Snapshot BFS, 30 nodes | evaluated, 42 tasks |
| Mini-SWE strong model | **BLOCKED** (no provider credential) |
| Mini-SWE local Qwen | not run on Phase 5 assignment tasks; Phase 4 evidence only |
| Database environment | **NOT IMPLEMENTED** |
| Git environment | **NOT IMPLEMENTED** |
| True cross-system environment | **NOT IMPLEMENTED** |
| Dynamic in-place recovery | **PARTIAL**: clean-state replan after slot removal |

## Controls

* Same allowed pairs, dependencies, slots, initial state, and goal for all systems.
* CP-SAT and Fast Downward receive the shared representation, not a plan.
* Product planner uses the frozen Rust engine; no core changes for benchmarking.
* Snapshot search uses independent state copies and native transitions, 30-node budget.
* Planner timeouts: 10 s product, 10 s CP-SAT, 20 s Fast Downward driver.
* Single CPU thread for primary planner/solver runs; no GPU or cloud.

## Freezing rules

* Task manifests and specs were generated before the final runs.
* Feasibility labels are independent of planner outcomes.
* Failed planner search is not labeled infeasible.
* No task is used as a code template.
* Raw results are persisted per condition.

## Scope failure

The requested six live environments were not built. This protocol therefore measures
the assignment core only, and must not be read as qualification of DB, Git, deployment
processes, or cross-system recovery.
