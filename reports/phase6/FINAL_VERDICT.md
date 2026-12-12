# Phase 6 Final Verdict

## Direct answers

1. **Why did the old architecture lose?** A* enumerated placement permutations:
   1,059,094 expanded states and 23,710,202 generated successors. The task was a
   bipartite assignment with dependency ordering, not a sequential search problem.
2. **OR-Tools mechanisms adopted?** Only the structural lesson: compact assignment
   constraints and propagation, implemented locally as matching. No OR-Tools code or
   dependency was adopted.
3. **Fast Downward mechanisms adopted?** No code. Its heuristic avoided the permutation
   blow-up, but the product needed structural matching rather than a larger heuristic
   stack.
4. **Investigated and rejected?** Hungarian/flow (no costs/multi-unit capacity in the
   frozen tasks), full CP propagation, symmetry/landmark machinery, localized repair
   (clean replan is already fast), and native OR-Tools integration.
5. **Unnecessary complexity removed?** None from production. Added ~217 lines and one
   module; no dependency; removed only an unused import. This is specialization, not a
   net simplification.
6. **Faster?** Yes: exact suite 296.6 s -> 0.715 s (**415x**), median ~10.0 s -> 0.013 s;
   dynamic 1/8 -> 8/8. Not faster than CP-SAT on the exact 42-task suite (0.574 s).
7. **More memory-efficient?** Not measured (peak RSS untested). Binary remains ~1.5 MB
   and no dependency was added.
8. **Equally/more accurate?** Yes on the implemented class: 33/33 feasible, 9/9
   infeasible, 0 invalid plans, 120 randomized differential cases with 0 mismatches,
   10,000 fidelity cases with 0 mismatches, 165/165 mutations rejected.
9. **Beat CP-SAT on a meaningful matched class?** At 250 and 500 all-edge assignment
   tasks in single runs: 5.04 s vs 6.78 s and 52.6 s vs UNKNOWN. It loses at the small
   42-task and blind suites.
10. **Beat Fast Downward?** On the assignment class: yes, 0.715 s vs 125.0 s exact and
    0.674 s vs 204.1 s blind, with matching correctness. Not a general planning claim.
11. **Where are competitors superior?** CP-SAT on small-suite latency and richer
    constraint models; Fast Downward on general sequential/PDDL planning; both remain
    superior outside the matching abstraction.
12. **New breaking point?** New native: 500 workloads in 52.6 s; above 500 and 10,000
    untested. CP-SAT: 500 UNKNOWN under 10 s. Old breakpoint was 16.
13. **SQLite/Git regression?** No observed regression: Phase 4 rerun 21/30, 34 ops;
    Phase 3 rerun 22/30, 34 ops.
14. **Simulation advantage preserved?** Semantics/fidelity preserved (10k/0); the new
    assignment win is algorithmic, not simulation-specific. A differentiated simulation
    advantage remains unproven for this class.
15. **Genuinely lightweight?** Yes within limits: 1.52 MB binary, no new dependency,
    6,857 production lines. The six live environments remain unbuilt.

## Verdicts

| Capability | Verdict |
|---|---|
| Deterministic assignment planning | **GO** |
| Generalized planning | **NO GO** |
| Cross-system planning | **NO GO / UNTESTED** |
| Resource optimization (simple assignment) | **CONDITIONAL GO** |
| Dynamic replanning (clean-state) | **CONDITIONAL GO**; in-place repair UNTESTED |
| Simulation fidelity | **GO** on assignment transitions |
| Infeasibility guarantees | **GO** for matching class; external CP-SAT otherwise |
| Performance vs Fast Downward | **CONDITIONAL GO** on assignment; general NO |
| Performance vs CP-SAT | **CONDITIONAL GO** at 250/500; NO at small exact suite |
| Performance vs strong Mini-SWE | **UNTESTED/BLOCKED** |
| Scalability | **CONDITIONAL**: 500 solved; 10k untested |
| Economic advantage | **CONDITIONAL**: zero tokens, no new dependency; CP-SAT also $0 |
| Enterprise readiness | **NO GO** |

## Five strongest verified advantages

1. 33/33 feasible and 9/9 infeasible on the exact Phase 5 assignment suite.
2. **415x** total-runtime reduction and a 768x median-latency reduction.
3. Zero search expansions on a class where the old product expanded >1M states.
4. No invalid plan, no fidelity mismatch, no mutation escape in the audited tests.
5. 500-workload scale solved natively in 52.6 s with no new dependency.

## Five biggest weaknesses

1. The fast path is assignment-specific; it does not generalize to DB/Git/deployment.
2. It is slower than CP-SAT on small and blind suites.
3. Peak memory/RSS and CPU breakdown were not instrumented.
4. No localized dynamic repair; no true cross-system environment.
5. Production complexity increased by ~217 lines; no net deletion.

## Exact new breaking point

**500 workloads / 52.6 s** for the native matching path (single run).
CP-SAT returns UNKNOWN at 500 under 10 s. 1,000/10,000 are untested.

## Algorithms worth adopting

* Matching for one-to-one assignment.
* Topological ordering for dependency sequencing.
* Optional CP-SAT/flow only when costs or multi-unit capacity appear.
Do not add a general heuristic stack for the matching class.

## Components to delete/defer

* Monolithic A* for assignment-shaped tasks.
* Any claim that the six environments were qualified (they were not).
* Localized dynamic repair until measurements demand it.
* Heavy solver integration unless the optional configuration is explicitly requested.

## Simulation differentiation

The assignment win is **not** evidence of a simulation advantage; CP-SAT wins without
simulation. Simulation fidelity remains strong, but a differentiated simulation edge is
still conditional on the earlier SQLite/Git evidence.

## Smallest next improvement

Extend the classifier to weighted/capacity assignment via min-cost flow, and add
in-place dynamic repair that preserves unaffected assignments. Then build one real
DB+Git cross-system task before claiming generalization.

No push or release. Commit locally only.
