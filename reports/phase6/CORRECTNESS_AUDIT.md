# Correctness Audit

## Native assignment fast path

| Test | Result |
|---|---:|
| Randomized differential tasks (n=3-9) | 120 |
| Feasibility mismatches vs independent matching | **0** |
| Replay failures on returned plans | **0** |
| Exact Phase 5 feasible tasks | **33/33** |
| Exact Phase 5 infeasible tasks | **9/9** classified infeasible |
| Invalid plans | **0** |
| Rust unit tests (existing + new) | **12/12** |

The randomized differential suite compares the new native solver against an independent
bipartite matching oracle and replays every returned plan through the native checker.

## Constraint preservation

* One workload per slot.
* Slot uniqueness.
* Declared compatibility.
* Dependency order.
* Goal completeness.
* Infeasible matching returns `infeasible`, not a timeout.

## Not tested

* Weighted/cost optimality: the frozen tasks have uniform action cost and no weighted
  objective, so Hungarian/min-cost claims are not made.
* Multi-unit capacity and multi-resource constraints: not represented.
* Exhaustive enumeration of every task up to 14 workloads: randomized differential tests
  are the evidence, not a formal proof.

## Verdict

Correctness is preserved for the implemented assignment class. The optimized path is
not a general constraint solver and must fall back for richer classes.
