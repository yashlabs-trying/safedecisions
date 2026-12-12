# Phase 4 Architecture

Branch: `phase4/industry-qualification` from `de56cab`.
Rust core unchanged.

## What was built

* Frozen **30 new executable tasks** (all executable configs not used in Phase 2/3:
  15 SQLite, 15 Git).
* Deterministic planner condition A on all 30.
* Mandatory **real-snapshot search** condition E on all 30. The Git adapter was
  repaired to preserve uncommitted worktree/index state; both conditions now solve
  the same 21 tasks.
* Competitor tests:
  * Fast Downward PDDL encoder/run on 8 encodable Git tasks.
  * OR-Tools CP-SAT encoder/run on all 13 supported SQLite tasks.
  * Mini-SWE-Agent 2.4.6 real agent loop with a SQLite tool adapter and local Qwen0.5B.
* A verifier bug fix: the native `fk_block` goal now checks the FK column, so
  impossible FK tasks cannot be "solved" by unconstrained native execution.
* Replay/raw-query audit: 21/21 successful plans replay, 0 goal mismatches.

## Not built

* SQLite PDDL, Git merge/protected PDDL, CP-SAT Git model.
* LLM goal translation, cross-system tasks/planner, adaptive router, counterfactual
  selection policy.
* DeepSeek/OpenCode Mini-SWE run (no provider credential present).

## Track structure

```
Track 1 structured: A planner, E snapshot, C Fast Downward, D OR-Tools
Track 2 end-to-end: F Mini-SWE, G planner + DeepSeek goal translation
```

A and E are evaluated on all 30; C on 8 Git; D on 13 SQLite; F on 13 SQLite with a
local model. B/G remain UNTESTED, not inferred.
