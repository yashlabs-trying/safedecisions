# Native Algorithm Optimization

## Changes

* Assignment fast path now carries compiled action IDs while building the allowed graph,
  avoiding a full-program label scan.
* Dense matching uses a free-slot first pass before augmenting DFS.
* Exact 42-task suite remains **33/33 feasible, 9/9 infeasible**, 0 invalid plans.
* 500-workload spec: **3.09 s total**, **32.5 ms engine planning**.

## Correctness

* 3 new Rust unit tests for matching/order.
* Existing 9 tests pass.
* Exact suite and dynamic suite re-replayed with the existing checker.
* No new dependency; no unsafe path.

## Limits

* Weighted assignment, multi-unit capacity, and multi-resource constraints were not
  implemented.
* Compile time dominates at 500; the 1,000/10,000 targets were not run.
* No CPU/RSS profiling beyond stage wall time.
