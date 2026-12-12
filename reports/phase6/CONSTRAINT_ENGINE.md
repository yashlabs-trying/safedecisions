# Constraint Engine

## Implemented

No general constraint-propagation engine was added. The native fast path recognizes the
exact assignment schema and uses:

* domain restriction from declared actions;
* bipartite matching for one-to-one feasibility;
* dependency topological ordering;
* native replay verification.

This is the smallest mechanism that preserves the frozen task semantics.

## Correctness

* Matching failure returns `infeasible`, not a timeout.
* Dependency cycles fall back to general search (`try_plan` returns None).
* Every emitted action is resolved back to a compiled action id.
* The existing `checkplan` verifier validates every action and invariant.

## Not implemented

Forward checking, propagation, symmetry reduction, lower-bound pruning, and a general
constraint engine. They were not justified for the simple matching class. Richer
multi-resource/capacity models remain outside the supported native fast path.

## Dependencies

No new production dependency. The matcher is independently written in Rust.
