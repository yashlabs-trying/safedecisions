# Algorithms and counterexamples

Let V and E count graph vertices and edges. For state search, b is branching,
h is the finite horizon, S is the number of reached states and P is the size of
one state plus its path. All guarantees assume accurate finite inputs, successful
evaluation and no budget exit.

| Route | Time and memory | Guarantee and limit |
|---|---|---|
| src/assign.rs:134–183 | O(VE), O(V+E) including graph | Integral one-to-one feasibility by augmenting paths. Restricted exact schema only. All matches have equal declared cost. |
| src/assign.rs:184–232 | O(V+E), O(V+E) | Iterative dependency postorder. A cycle is infeasible only because all jobs and prerequisites are mandatory. |
| src/search.rs:184–257 | Up to O(b^h) generated paths and O(SP) space with path copies | BFS minimizes action count within the horizon. Evaluation failures preclude a no-plan certificate. |
| src/search.rs:300–440 | Exponential worst case, O(generated nodes) arena plus state chunks | UCS assumes finite nonnegative costs. A* additionally needs admissible heuristics with zero goal estimate for an optimality claim. Per-state dominance uses both remaining horizon and cost. |
| src/search.rs:445–564 | O(hwb log(wb)) candidate sorting for width w plus transition costs and visited storage | Beam truncation is incomplete. No proof from exhaustion. |
| src/search.rs:565–729 | Up to budget times horizon rollouts plus selection and applicability scans. Tree grows with budget. | Monte Carlo produces a witness only. No optimum or negative proof. |
| src/verify.rs:378–514 | Bounded reachable graph, O(SP) trace storage, equality after hashing | Exhaustive for the requested horizon when complete. Budget exit is UNKNOWN. |
| scripts/phase8_allocate.py | External exact matching or flow for unit demand. General vector assignment may require exponential CP search. | External only. Integer costs and capacities. No proof from timeout or merely feasible incumbent. |
| scripts/phase8_recover.py | One suffix scan plus resimulation or one new full solve | No optimality guarantee for reuse. It relies on fixed constant writes and equality guards. |

`tests/hardening.rs` checks a cheaper detour arriving too late to reach the goal,
a missing rollout suffix, post-terminal behavior, numeric and input boundaries.
`src/assign.rs` exhaustively tests all 512 three-by-three graphs against enumeration
and a 10,000-job alternating chain with an acyclic and cyclic order. See raw/lib.txt
and raw/rust.txt. The external routes were tested against exhaustive enumeration
in raw/allocation.jsonl. No independent general constraint propagation or symmetry
reduction is implemented. Source-state hashing is a lookup accelerator. It cannot
replace exact comparison or act as a receipt.

Open scope includes mixed real/integer precision beyond exact f64 representation,
general cost-optimality verification, and worst-case search under memory pressure.
An untrusted heuristic can invalidate an A* optimality claim.
