# Phase 5 Final Verdict

## Status: PARTIAL qualification. The product lost the one fully implemented Phase 5 suite.

## Verdict table

| Capability | Verdict |
|---|---|
| Deterministic planning, small structured tasks | **CONDITIONAL GO** (Phase 4 evidence; Phase 5 assignment fails at scale) |
| Generalized planning | **NO GO** |
| Cross-system planning | **NO GO / UNTESTED** |
| Resource optimization | **NO GO** for product; CP-SAT wins |
| Dynamic replanning | **NO GO** for product; CP-SAT 8/8 |
| Simulation fidelity | **CONDITIONAL GO** on assignment transitions only |
| Infeasibility guarantees | **NO GO** for product; CP-SAT proves all 9 |
| Performance vs Fast Downward | **NO GO**: 11/33 vs 33/33 |
| Performance vs OR-Tools CP-SAT | **NO GO**: 11/33 vs 33/33; 296.6 s vs 0.574 s |
| Performance vs strong-model Mini-SWE | **UNTESTED/BLOCKED** |
| Computational scalability | **NO GO**: product breaks at 16 workloads |
| Economic advantage | **NO GO on this suite**: CP-SAT is faster at $0 and zero tokens |
| Enterprise readiness | **NO GO** |

## Measured result

* Product A*: 11/33 feasible assignment tasks, 25 timeouts, 0 invalid plans.
* Fast Downward: 33/33 feasible, 125 s.
* CP-SAT: 33/33 feasible, 9/9 infeasible proofs, 0.574 s.
* Snapshot BFS: 0/33 within 30 nodes, 110,889 transitions.
* Dynamic replanning: product 1/8, CP-SAT 8/8, snapshot 0/8.
* Fidelity: 10,000 single-transition cases, 0 mismatches, 0 false SAFE.
* Mutation audit: 165/165 invalid plans rejected.

## Five strongest verified advantages

1. The native verifier rejected every deliberately invalid assignment plan tested
   (165/165), with no false SAFE.
2. Simulation and native execution agreed on all 10,000 single-transition cases in this
   abstraction.
3. The product never emitted an invalid plan during the assignment benchmark, even when
   it failed by timeout.
4. The planner remains zero-token and deterministic; no model/API cost was incurred.
5. The shared representation can be compiled to CP-SAT and Fast Downward without
   changing the native verifier.

## Five biggest weaknesses

1. **Search explosion**: A* over assignment permutations times out at 16 workloads.
2. **No scalable constraint reasoning**: no decomposition, dominance, or matching
   heuristic; CP-SAT solves the same tasks in milliseconds.
3. **No real environment coverage**: DB, Git, live deployment, and cross-system
   recovery were not built. The assignment model is not those environments.
4. **No proof-producing infeasibility**: 5/9 infeasible tasks timed out; only 3
   exhausted the frontier. Timeouts are not proof.
5. **Strong-model Mini-SWE is blocked**, so the most important end-to-end comparison is
   missing.

## Exact breaking point

**Product A*: 16 workloads** (timeout at 8 s; 12 workloads 0.57 s, 16 workloads >8 s).
**CP-SAT: 500 workloads** under a 10 s cap (UNKNOWN; 250 solved in 6.35 s).
Fast Downward was still solving at 24 workloads and was not tested higher.

## Competitor algorithms worth adopting

* CP-SAT direct assignment/constraint model, or its matching decomposition.
* Fast Downward's heuristic/landmark search for structured state spaces.
* A decomposition/topological planner for independent assignment subproblems.
Do not build a new proprietary solver when CP-SAT wins this class.

## Components to delete/defer

* The claim that monolithic BFS/A* is sufficient for large assignment problems.
* Snapshot BFS as a competitive baseline at a 30-node budget.
* Any proposal to add adaptive/hybrid orchestration before solving this search failure.
* The Phase 5 database/Git/cross-system claims: not implemented, so defer.

## Does simulation provide a genuinely differentiated advantage?

**Not demonstrated in Phase 5.** On the assignment suite, CP-SAT solves exactly without
simulation and is orders of magnitude faster. Phase 4's SQLite/Git snapshot advantage is
a narrower result and does not transfer to this constraint problem. The simulation
advantage remains **CONDITIONAL** and unproven for complex workloads.

## Smallest improvements needed to become competitive

1. Add a decomposition/matching or CP-SAT fallback for independent assignment tasks
   before expanding search.
2. Generalize the CP-SAT/Fast Downward encoders to import schema/constraint metadata
   rather than hand-building assignment actions.
3. Add proof-producing infeasibility (CP-SAT status) instead of treating timeout as
   failure.
4. Build one real DB+Git cross-system task and one real deployment task before claiming
   domain generalization.
5. Repeat Mini-SWE with an authorized DeepSeek credential.

## Scope statement

This Phase 5 pass is **PARTIAL**. It found a real breaking point and a real competitor
loss. It did not implement the six required environments, the full scaling matrix, or
the strong-model agent comparison. Those remain UNTESTED, not inferred.

No push or release; commit locally only.
