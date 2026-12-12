# First run of the Phase 8 manifest

Commit `76b569c` froze `sealed.json`, action construction, event timing, independent
checks and budgets before running the fifty cases. The planner receives only the
domain and goal. Feasibility labels and the verifier are withheld from it. The same
author designed the fixtures and the code. This is a held-out instance run, not an
external blind study. Some families differ mostly in records, action costs or topology.
Development results use separate seeds and negative IDs. No historical task is counted.

| Domain | Verified | Frontier exhausted | Unsupported |
|---|---:|---:|---:|
| Git | 9 | 1 | 0 |
| SQLite | 9 | 1 | 0 |
| HTTP | 10 | 0 | 0 |
| Config | 9 | 0 | 1 |
| Cross | 8 | 2 | 0 |

All 45 designated feasible instances passed. Four bounded searches exhausted their
frontiers. One symlink case was declined before planning. Coverage is 45/50 of the
whole list and 45/45 of intended feasible tasks. These are fixture labels, not
evidence for an unknown distribution. The solver uses a horizon of 48, 15,000
expansions, ten-second CLI calls and a 45-second alarm per task. Resources exclude
remote execution. Individual records `raw/sealed_1.json` through `raw/sealed_50.json`
include observed states, chosen plan, verdict, evidence, durations and drift where
applicable. Ports and timings are not reproducible identifiers.

The frozen input plus the code at that commit specify initial state, permitted
actions, costs, dependencies, goal, invariants and post-plan event. Unsupported 39
has no plan. Events run after the first verification and before any mutation.
The manifest's minimum-cost cases use positive integer costs. Search optimality
is conditional on the finite model, horizon and complete exploration.
