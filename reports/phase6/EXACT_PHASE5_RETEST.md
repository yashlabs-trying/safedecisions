# Exact Phase 5 Retest

## Task-count explanation

Phase 5's aggregate was **42 tasks = 12 development + 30 sealed**. The sealed subset is
the qualification set; development tasks were used for implementation/tuning and are
reported separately here. Neither set was modified for Phase 6.

## Structured assignment comparison (42 tasks; 33 feasible, 9 infeasible)

| Metric | Old product A* | New native | CP-SAT | Fast Downward |
|---|---:|---:|---:|---:|
| Feasible solved | 11/33 | **33/33** | 33/33 | 33/33 |
| Infeasibility proved | 0/9 | **9/9** | 9/9 | 9/9 unsolved, not a proof |
| Invalid plans | 0 | 0 | 0 | 0 |
| Expanded states | 1,059,094 | **0** | n/a | not measured |
| Generated successors | 23,710,202 | **0** | n/a | not measured |
| Total wall | 296.6 s | **0.715 s** | 0.574 s | 125.0 s |
| Median task | ~10.0 s | 0.013 s | 0.008 s | 2.97 s |
| Dynamic replanning | 1/8 | **8/8** | 8/8 | not run |

New product improved 11 -> 33 feasible, 0 -> 9 proofs, and 296.6 -> 0.715 s: a **415x**
wall-time reduction, exceeding the 100x target.

## Paired result

No old success was lost. New product gained every feasible case; no invalid plan was
introduced. All new plans were replay-verified.

## Remaining gaps

* CP-SAT is still 1.25x faster on the exact 42-task suite (0.574 vs 0.715 s).
* Fast Downward is slower on this suite because of driver startup.
* The assignment class is simpler than real DB/Git/deployment semantics.
