# Removed Complexity

## Production

No production module, dependency, or public interface was removed in Phase 6. The
audit found no measured dead production path that could be removed safely, and the core
Rust semantics were intentionally preserved.

## Added complexity (minimal)

* One ~217-line assignment module.
* One dispatch in `cmd_plan`.
* One search enum variant.
* No new crate dependency.

## Why no heuristic stack was added

Profiling showed that the entire failure was permutation search on an assignment.
Adding heuristics, landmarks, CP propagation, or a solver framework would have increased
code and maintenance without improving the selected class. The matching path removes
1,059,094 expansions on the Phase 5 suite.

## Rejected additions

* Hungarian/flow: no costs or multi-unit capacities in the frozen tasks.
* CP-SAT native integration: measured 0.574 s but would add a heavyweight dependency;
  retained as optional external comparison only.
* Localized dynamic repair: not needed to reach 8/8; clean replan is ~10-20 ms.
* Adaptive/router layers: no measured need.

## Honest limitation

This is a net **addition** of ~217 production lines, not a net deletion. The system is
not smaller; it is specialized where the old search was computationally wrong for the
task class.
