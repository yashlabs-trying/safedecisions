# What is optimal

Each accepted task supplies integer prices for each operation in two dimensions. The user names one priority, either cost or completion time. No inferred weights. Resource use and recovery are not optimized independently. Protected state, mandatory prerequisites, permitted actions and termination are hard constraints. Every path is complete and has known total price before simulation. Order paths by (declared price, menu index). Once a feasible candidate is found, no remaining path has lower price. Ties are resolved by index. This establishes a zero gap inside the enumerated menu under the declared contract only.

The Phase 12 parser and transition function model the prerequisite, edit and activation as bounded integer states. A cache keyed by exact phase and operation shares transitions within one compilation. The side-effect grader remains independent. Rejection, unsupported meaning, missing policy, infeasibility within the explicit menu and budget exhaustion are distinct. An interrupted enumeration may expose an incumbent without permission to execute it. No unbounded infeasibility claim. The public monitor checks action order independently and binds the chosen path and version to an exact byte snapshot. A mismatch prevents execution.

| Policy | Ready / 48 | Minimum price / 48 | Correct first operation / 48 | Simulated transitions |
|---|---:|---:|---:|---:|
| First feasible |48|24|39|0|
| Exhaustive G |48|48|48|312|
| Pruned F |48|48|48|139|

F expanded 77 recipes versus 156 in G, pruned 79 and reused 25 transition results. The 55.45% reduction in simulated transitions did not produce a comparable end-to-end speedup. Across 24 cost-priority decisions the total selected price was 87 cost units. Across 24 time-priority decisions the total was 82 time units. These are distinct declared units. F made 132 authorized operations and no corrective attempts. Each optimal 48/48 result has a descriptive 95% Wilson interval of 92.59–100%. First feasible gives a useful comparison because correct execution alone would obscure 24 inferior choices.

The phase model does not prove that the curated patch repairs arbitrary code. Every accepted F trajectory achieved its intended artifact outcome in a separate post-execution check. This is measured predicted completion precision, not certification of all internal effects before acting.
