# Phase 4 Architecture

Branch: `phase4/industry-qualification` from `de56cab`.
Rust core unchanged.

## What was built

* Frozen **30 new executable tasks** (all executable configs not used in Phase 2/3:
  15 SQLite, 15 Git).
* Deterministic planner condition A on all 30.
* Mandatory **real-snapshot search** condition E on all 30 (SQLite snapshots and Git
  clones), with a documented SQLite result and an incomplete Git adapter.
* Competitor checkouts and smoke tests: Fast Downward (built), OR-Tools CP-SAT
  (installed/smoke), Mini-SWE-Agent (inspected, no adapter).
* A verifier bug fix: the native `fk_block` goal now checks the FK column, so
  impossible FK tasks cannot be "solved" by unconstrained native execution.

## Not built

* PDDL encoder for Fast Downward; CP-SAT model encoder for the tasks.
* LLM goal translation, cross-system tasks/planner, adaptive router, counterfactual
  selection policy.
* Mini-SWE-Agent execution against these tasks.

## Track structure

```
Track 1 structured: A planner, E snapshot, C Fast Downward, D OR-Tools
Track 2 end-to-end: F mini-swe, G planner + DeepSeek goal translation
```

Only A and a partial E were actually evaluated. B is the same planner on the new
suite; C/D/F/G are UNTESTED, not inferred.
