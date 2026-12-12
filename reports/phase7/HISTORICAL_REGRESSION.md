# Historical Regression

| Benchmark | Previous | Phase 7 rerun |
|---|---:|---:|
| Phase 3 sealed deterministic | 22/30 | **22/30**, 34 ops |
| Phase 4 SQLite/Git | 21/30 | **21/30**, 34 ops |
| Exact Phase 5 assignment | 33/33 feasible | **33/33**, 9/9 infeasible |
| Phase 6 blind assignment | 25/25 feasible | not rerun in Phase 7 |
| Phase 6 dynamic | 8/8 | not rerun in Phase 7 |
| Rust tests | 12/12 | **12/12** |

No historical task was lost and no unsafe/false-SAFE regression was observed. Phase 3/4
wall times differ from older sessions and are not a controlled comparison.

## Fresh evidence

The 50-task real manifest is a regression/qualification set, not a fresh blind set.
Git/SQLite tasks are historical Phase 4 environments; filesystem/deployment/cross tasks
are new Phase 7 environments.
