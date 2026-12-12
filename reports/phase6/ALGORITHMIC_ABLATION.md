# Algorithmic Ablation

| Condition | Feasible solved | Infeasible | Wall | Code | Status |
|---|---:|---:|---:|---:|---|
| A0 Frozen Phase 5 A* | 11/33 | 0/9 proved | 296.6 s | existing | measured |
| A1 improved state representation | — | — | — | none | NOT IMPLEMENTED |
| A2 constraint propagation | — | — | — | none | NOT IMPLEMENTED |
| A3 variable/action ordering | — | — | — | none | NOT IMPLEMENTED |
| A4 symmetry reduction | — | — | — | none | NOT IMPLEMENTED |
| A5 improved heuristic search | — | — | — | none | NOT IMPLEMENTED |
| A6 specialized matching | 33/33 | 9/9 | **0.715 s** | ~200 lines | measured |
| A7 combined native architecture | 33/33 | 9/9 | 0.715 s | A6 + dispatch | measured |
| A8 optional CP-SAT | 33/33 | 9/9 | 0.574 s | external | measured |

A1-A5 were not implemented because profiling showed the assignment class had an exact
polynomial solution. Adding general search improvements would have increased code and
maintenance without addressing the dominant permutation problem.

A6/A7 are the selected architecture. A8 remains optional and external.

## Fresh blind set

30 unseen tasks: 25 feasible, 5 infeasible. New product, CP-SAT, and Fast Downward all
solved 25/25; the product proved all 5 infeasible. Product 0.674 s, CP-SAT 0.427 s,
Fast Downward 204.1 s.

## Decision

Keep the specialized matching path. Do not add A1-A5 for this class.
