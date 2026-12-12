# Phase 7 Competitive Scorecard

## Real 50-task manifest

| Environment | Tasks | Solved | Infeasible | Execution |
|---|---:|---:|---:|---|
| Git | 10 | **10** | 0 | real git |
| SQLite | 10 | **5** | **5** | real DB |
| Filesystem | 10 | **10** | 0 | real files |
| Deployment | 10 | **10** | 0 | real child processes |
| Cross (file+DB+process) | 10 | **10** | 0 | real, no Git |
| **Total** | **50** | **45** | **5** | mixed |

All 45 feasible tasks were solved; the 5 SQLite infeasible tasks were correctly
unsolved. This is **45/45 supported-feasible**, not 50/50 because 5 are impossible.

## Mathematical optimization

| Metric | Product native | CP-SAT | OR-Tools specialized |
|---|---:|---:|---|
| Matching 42 tasks | 33/33, 0.56 s | 33/33, 0.574 s | not run |
| Blind 30 | 25/25, 0.674 s | 25/25, 0.427 s | not run |
| 500 assignment | **3.09 s** | UNKNOWN 10 s | not run |
| Weighted assignment | UNTESTED | UNTESTED | UNTESTED |
| Capacity/multi-resource | UNTESTED | UNTESTED | UNTESTED |

## Sequential/real engineering

| Metric | Product | Fast Downward | Snapshot |
|---|---|---|---|
| Real Git/SQLite/FS/deploy | see above | **UNTESTED** | **UNTESTED** |
| Assignment suite | 33/33 | 33/33, 125 s | 0/33 at 30 nodes |
| Real cross-system | 10/10 partial | UNTESTED | UNTESTED |

## End-to-end agents

| Metric | Product + model | Mini-SWE + DeepSeek |
|---|---|---|
| Goal translation | UNTESTED | BLOCKED |
| Verified completion | UNTESTED | BLOCKED |
| Tokens/cost | N/A | BLOCKED |

## Pareto summary

* Assignment class: CP-SAT wins small/blind latency; native product wins the 500-case
  measured run.
* Real environments: no competitor comparison exists, so no competitive claim.
* Strong-model agent: no result.
