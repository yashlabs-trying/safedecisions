# Phase 7 Algorithm Selection

| Class | Implemented | Algorithm | Status |
|---|---|---|---|
| One-to-one assignment | yes | bipartite matching + topo order | tested |
| Weighted one-to-one | no | Hungarian/min-cost matching | UNTESTED |
| Capacity-constrained allocation | no | flow / CP-SAT | UNTESTED |
| Dependency scheduling | yes for simple DAG | topological order | tested in FS/deploy/cross |
| Multiple resource dimensions | no | CP-SAT | UNTESTED |
| Sequential state transitions | partial | existing A* fallback | tested on FS/deploy/cross small |

The new fast path is gated to the exact `assigned/used` assignment schema. It does not
silently accept costs or capacities it cannot preserve; other specs fall back to the
general planner.

## Unsupported

Weighted objectives, multiple capacity units, multi-resource feasibility, and general
constraint problems are not claimed. OR-Tools remains the appropriate external option
for those classes.
