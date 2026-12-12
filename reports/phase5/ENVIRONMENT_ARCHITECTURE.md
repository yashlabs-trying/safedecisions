# Phase 5 Environment Architecture

## Implemented scope

Phase 5 implements one shared **assignment/deployment/resource abstraction**:

* Workloads/services must be assigned to slots/nodes.
* Slots are capacity-1 in the executable model.
* Compatibility is represented by allowed workload-slot pairs.
* Dependencies require prerequisite workloads to be assigned first.
* The goal is complete assignment; infeasibility comes from matching constraints.

It is compiled into:

1. Product planner specification (`reports/phase5/specs/*.json`).
2. CP-SAT direct assignment model.
3. Fast Downward PDDL.
4. Independent native-state snapshot BFS.

## Frozen workload

* 12 development tasks.
* 30 sealed tasks: 10 hard, 10 very hard, 10 extreme.
* Families: deployment-like dependencies (8), resource compatibility (8), combined
  (8), dynamic-event variants (6).
* Every task is generated from a seed; no generated task contains a solution sequence.

## Execution and verification

Native execution is an isolated Python state machine. It checks:

* workload not already assigned;
* slot not already occupied;
* pair is allowed;
* dependencies are already assigned.

The final state is checked independently of the planner. CP-SAT and Fast Downward plans
are replayed through the same native checker. Task feasibility labels come from an
independent bipartite matching oracle, not from the planner.

## Deliberate limitations

* This is **not** a real distributed deployment: no 12-30 live processes, ports, health
  checks, rollback, or OS-level resource enforcement. `deploy` is a model-only family.
* It is **not** a 10-30 table SQLite migration environment.
* It is **not** a real 10-30 branch Git environment.
* It does not implement a true multi-system recovery environment.
* `dynamic` tasks remove a slot and replan from a clean state; this is not in-place
  recovery with preserved assignments.
* Database, Git, cross-system, and strong-model Mini-SWE conditions are **UNTESTED**.

These are scope failures of this Phase 5 pass, not evidence about those systems.
