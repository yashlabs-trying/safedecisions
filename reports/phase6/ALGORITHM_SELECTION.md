# Algorithm Selection

## Classification

| Structure | Required semantics | Chosen algorithm |
|---|---|---|
| One-to-one compatible assignment, dependency order | slot uniqueness, allowed pairs, prerequisite order | **bipartite matching + topological order** |
| Weighted one-to-one assignment | additive cost, no dependencies | Hungarian (not needed here) |
| Capacity > 1 / multi-resource | additive capacities, compatibility/cost | min-cost flow / CP-SAT (not needed in Phase 5 tasks) |
| Pure dependency order | precedence only | topological sort |
| Sequential state transitions | action history, intermediate safety | heuristic search / CP-SAT (fallback) |

## Why matching is correct here

Phase 5 tasks assign each workload to one capacity-1 slot, with compatibility and
dependencies. Matching finds a complete assignment; a topological order of the
dependency DAG turns it into a valid execution sequence. Native replay verifies every
intermediate step. No cost or multi-unit capacity is dropped because the frozen tasks
do not contain them.

## Rejected for this suite

* Hungarian: no costs in the frozen assignment objectives.
* Min-cost flow: no multi-unit capacities or additive resource budgets.
* General CP-SAT engine: unnecessary for the simple matching class; retained only as an
  external comparison.
* Heuristic state-space search: retained as fallback for non-assignment tasks, but not
  used where matching is exact.

## What would require a different algorithm

Weighted, multi-resource, capacity-constrained, or sequential tasks must not be routed
to plain matching. They remain on general search or an explicit future
constraint/flow backend. The dispatch is based on the exact schema shape; otherwise it
falls back.
