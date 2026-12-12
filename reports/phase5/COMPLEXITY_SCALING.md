# Phase 5 Complexity Scaling

## Method

All-edge assignment tasks with `n` workloads and `n` slots. One parameter varied:
state/action size. Product A* had an 8 s hard timeout; CP-SAT had 10 s; Fast Downward
was run up to 24 workloads. Larger 500/1000 cases were CP-SAT-only.

## Measured curve

| Entities | Product | CP-SAT | Fast Downward |
|---:|---|---|---|
| 8 | solved 0.04 s | OPTIMAL 0.006 s | solved ~3.36 s |
| 10 | solved 0.15 s | OPTIMAL 0.004 s | solved ~3.41 s |
| 12 | solved 0.57 s | OPTIMAL 0.005 s | solved ~2.90 s |
| 16 | **timeout 8 s** | OPTIMAL 0.007 s | solved ~3.20 s |
| 20 | timeout | OPTIMAL 0.012 s | solved ~2.99 s |
| 24 | timeout | OPTIMAL 0.024 s | solved ~3.12 s |
| 32 | timeout | OPTIMAL 0.042 s | not run |
| 50 | timeout | OPTIMAL 0.14 s | not run |
| 100 | timeout | OPTIMAL 1.69 s | not run |
| 250 | timeout | OPTIMAL 6.35 s | not run |
| 500 | not run | **UNKNOWN at 10 s** | not run |
| 1000 | not run | **UNKNOWN at 10 s** | not run |

CP-SAT time grows roughly superlinearly between 100 and 250 entities; 500 exceeds the
10 s cap. Product growth jumps from 0.57 s at 12 to timeout at 16.

## Breaking points

* Product planner: **16 workloads**, 8 s timeout.
* CP-SAT: **500 workloads**, 10 s cap (UNKNOWN; not proven infeasible).
* Fast Downward: measured only to 24; no breakpoint found.

## Not tested

Action count, constraint count, dependency depth, branching factor, cross-system
coupling, dynamic-change count, and 10,000 entities were not separately varied. The
required full scaling matrix is **PARTIAL/UNTESTED**, not claimed.
