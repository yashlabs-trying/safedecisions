# Phase 6 Competitive Scorecard

## Exact Phase 5 suite (42 tasks, 33 feasible, 9 infeasible)

| Metric | Old product | New native | Fast Downward | CP-SAT |
|---|---:|---:|---:|---:|
| Feasible solved | 11/33 | **33/33** | 33/33 | 33/33 |
| Infeasibility proved | 0/9 | **9/9** | 9/9 unsolved, not proved | 9/9 |
| Invalid plans | 0 | 0 | 0 | 0 |
| Total wall | 296.6 s | **0.715 s** | 125.0 s | **0.574 s** |
| Median task | ~10.0 s | 0.013 s | 2.97 s | 0.008 s |
| CPU time | UNTESTED | UNTESTED | UNTESTED | UNTESTED |
| Peak RSS | UNTESTED | UNTESTED | ~12 MB task | UNTESTED |
| Plan cost | 1/action | 1/action | 1/action | 1/action |
| Dynamic replan | 1/8 | **8/8** | UNTESTED | **8/8** |
| Max solved scale | 12 | **500** | 24 tested | 250 (500 UNKNOWN) |
| Startup | not isolated | not isolated | ~3 s/task | package init |
| Mandatory deps | 2 crates | 2 crates | external | external |
| Footprint | ~1.5 MB binary | ~1.5 MB binary | ~179 MB build | ortools package |

## Blind suite (30 unseen: 25 feasible, 5 infeasible)

| System | Feasible | Infeasible | Wall |
|---|---:|---:|---:|
| New native | 25/25 | 5/5 | 0.674 s |
| CP-SAT | 25/25 | 5/5 | **0.427 s** |
| Fast Downward | 25/25 | 5/5 unsolved | 204.1 s |

## Pareto position

* Exact small suite: CP-SAT wins latency; new native matches correctness/infeasibility.
* Blind suite: CP-SAT wins latency; new native matches correctness.
* Scaling 250/500: new native wins the measured single runs (5.04 s/52.6 s vs 6.78 s/UNKNOWN).
* Fast Downward is dominated on this assignment class after driver overhead, though it
  was not tested above 24 workloads.

## Honest limits

No CPU-time or RSS instrumentation was completed. No weighted/multi-resource comparison
exists. The six live environments remain unimplemented.
