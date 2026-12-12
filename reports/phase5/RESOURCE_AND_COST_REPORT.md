# Phase 5 Resource and Cost Report

## Measured compute

| Condition | Tasks | Wall | Tokens | API cost | Notes |
|---|---:|---:|---:|---:|---|
| Product A* | 42 | 296.6 s | 0 | $0 | 10 s/task cap |
| CP-SAT | 42 | 0.574 s | 0 | $0 | 1 worker |
| Fast Downward | 42 | 125.0 s | 0 | $0 | ~3 s driver/task |
| Snapshot BFS | 42 | not instrumented | 0 | $0 | 110,889 ops |
| Mini-SWE DeepSeek | — | UNTESTED | — | — | credential blocked |
| Mini-SWE local (Phase 4 only) | 13 | 1,079 s | 22,252 | $0 | not Phase 5 |

## Memory and disk

* CP-SAT peak RSS was not separately instrumented.
* Fast Downward peak memory was ~12 MB on the observed tasks (driver reports), excluding
  Python/process overhead.
* Snapshot state copies are in-memory dictionaries; disk I/O not measured.
* No GPU, cloud, or rented infrastructure was used.

## Engineering overhead

* Product representation: generated JSON specs, no core Rust changes.
* CP-SAT encoder: ~100 lines, assignment-specific.
* PDDL encoder: ~90 lines, assignment-specific.
* Native checker: shared Python state machine.
* The six real environments were not built; their engineering cost is not included.

## Cost per verified success

* Product: 11 successes, ~27 s/success, $0.
* CP-SAT: 33 successes, ~0.017 s/success, $0.
* Fast Downward: 33 successes, ~3.8 s/success, $0.
* Snapshot: 0 successes within budget.

## Caveat

Wall time comparisons include different startup/encoding scopes. CP-SAT's direct model
does not solve the same richer environments as the product because no such environments
exist in this pass.
