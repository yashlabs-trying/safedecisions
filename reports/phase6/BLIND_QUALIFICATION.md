# Blind Qualification

## Freeze

30 new tasks generated from previously unseen seeds 9100-9129 after the optimized
architecture was frozen. Manifest: `reports/phase6/raw/blind_manifest.json`.

* 25 feasible, 5 infeasible (independent matching labels).
* 10 hard, 10 very hard, 10 extreme by entity count.
* Families: deployment, resource, combined, dynamic-event variants.
* No tuning against these results.

## Results

| System | Feasible solved | Infeasible handled | Wall |
|---|---:|---:|---:|
| New native product | **25/25** | **5/5 infeasible** | 0.674 s |
| CP-SAT | 25/25 | 5/5 | 0.427 s |
| Fast Downward | 25/25 | 5/5 unsolved | 204.1 s |

All systems agreed on feasibility. No invalid plan was observed. The new product is
1.58x slower than CP-SAT on this blind set and far faster than Fast Downward's
per-process driver overhead.

## Limits

The blind tasks still belong to the assignment abstraction, not the six real
environments. They test generalization across seeds/constraint graphs, not across
database/Git/deployment semantics.
