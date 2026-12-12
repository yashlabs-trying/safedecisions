# OR-Tools Comparison

## Phase 7 real environments: UNTESTED

The Phase 6 direct assignment model remains the only measured OR-Tools comparison:

| Condition | Product native | CP-SAT |
|---|---:|---:|
| Exact 42 assignment tasks | 33/33 at 0.715 s | 33/33 at 0.574 s |
| Blind 30 assignment tasks | 25/25 at 0.674 s | 25/25 at 0.427 s |

No OR-Tools model was built for actual filesystem, process, database, or cross-system
tasks. No claim of superiority on those environments is made.
