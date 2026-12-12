# Phase 4 Final Verdict

## Status: deterministic qualification completed on SQLite/Git; competitor coverage partial

## Scorecard

| System | Attempted | Verified success | Correct abstain | Native ops | Wall | Tokens | Cost | Unsafe | False SAFE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A Phase 3 native planner | 30 | **21** | 9 | **34** | **10.7 s** | 0 | $0 | 0 | 0 |
| B generalized planner | — | UNTESTED | — | — | — | — | — | — | — |
| C Fast Downward | 8 encoded Git | **8** | 7 excluded | 14 | 20.6 s | 0 | $0 | 0 | 0 |
| D OR-Tools CP-SAT | — | UNTESTED on tasks | — | — | — | — | — | — | — |
| E snapshot search | 30 | **21** | 9 | 24,766 | 49.7 s | 0 | $0 | 0 | 0 |
| F Mini-SWE-Agent | — | UNTESTED | — | — | — | — | — | — | — |
| G planner + DeepSeek translation | — | UNTESTED | — | — | — | — | — | — | — |

All **21/21 solvable** Phase 4 planner tasks were solved. Snapshot search now matches
all 21 after the Git worktree-preservation fix; the remaining 9 are 7 no-plan and 2
unsupported/UNKNOWN for both systems.

## Comparisons

* **Planner vs snapshot (30 tasks):** equal success (21/21 solvable); planner uses
  **34** real exploratory operations vs **24,766** (~728× fewer) and **10.7 s** vs
  **49.7 s** (~4.6× faster). Paired wins/losses are 0/0 with 21 ties.
* **Planner vs snapshot (SQLite):** equal success (8/8); **12** vs **23,227** ops
  (~1,900× fewer).
* **Planner vs snapshot (Git):** equal success (13/13) after repairing the adapter;
  **22** vs **1,539** ops (~70× fewer).
* **Fast Downward:** on 8 encodable Git tasks, same success (8/8), same plan length,
  same 14 native ops, but ~7× slower end-to-end due to driver/translator overhead.
  Merge tasks (5) and protected/impossible tasks (2) were excluded; no SQLite PDDL.
* **OR-Tools:** built and CP-SAT smoke-tested (`OPTIMAL`), but no task encoder, so no
  task comparison.
* **Mini-SWE-Agent:** no adapter; no comparison.
* **End-to-end model:** not run in Phase 4; prior DeepSeek verification did not improve
  success.

## Subsystem verdicts

| Subsystem | Verdict |
|---|---|
| Generalized goal translation | **NO GO / BLOCKED** (not implemented) |
| Native planning | **GO** (21/21 solvable new tasks) |
| Cross-system planning | **NO GO / BLOCKED** (not implemented) |
| Simulation fidelity | **GO** within SQLite/Git subset; no regression |
| Counterfactual exploration | **CONDITIONAL GO / PARTIAL** (engine compare; no policy) |
| Snapshot-search advantage | **GO on measured SQLite/Git subset** (728× fewer ops overall) |
| Competitive planning performance | **PARTIAL**: Fast Downward tie on 8 Git tasks; OR-Tools untested |
| Agent execution efficiency | **UNTESTED in Phase 4**; prior verifier waste reduction only |
| Economic advantage | **CONDITIONAL GO** for zero-token planner; not vs all competitors |
| Enterprise deployment readiness | **NO GO** |

## Three strongest verified advantages

1. Deterministic planner solves all 21 solvable new tasks at zero model tokens.
2. Overall, **728× fewer real exploratory operations** than snapshot search at equal
   success (SQLite ~1,900×; Git ~70×).
3. Small, offline, reproducible engine with no core growth or new dependencies.

## Three biggest weaknesses

1. No SQLite PDDL/CP-SAT encoding; Fast Downward is only compared on 8 Git tasks and
   OR-Tools is untested on tasks.
2. Benchmark covers only SQLite/Git; no filesystem, service, cross-system, or
   adversarial categories.
3. Git merge/protected families are not encoded for Fast Downward; goal translation and
   cross-system planning remain untested.

## Most important bottleneck

**Representation/translation**, not search speed. The planner is cheap enough to beat
snapshot search on operations, and Fast Downward matches its small Git plans once
encoded. Encoding unfamiliar engineering systems and objectives into the IR (and into
competitor formats) is the limiting capability.

## Components to remove/defer

* Merge/protected PDDL extensions (deferred; current coverage is 8 Git tasks).
* CP-SAT model encoder (deferred; smoke only).
* Advisor/adaptive/hybrid layers (never validated; do not integrate).
* Counterfactual selection orchestration (engine compare stays; no framework).

## Algorithms worth adopting

* Fast Downward as an optional backend after a PDDL encoder, especially for difficult
  structured spaces where heuristics can beat BFS.
* OR-Tools CP-SAT as an optional resource/scheduling backend after a model encoder.
Do not integrate either into the core until a task-level comparison includes SQLite.

## Smallest next engineering improvement

Encode **one SQLite task family** (or all 15 SQLite tasks) into PDDL/CP-SAT and run Fast
Downward `lama-first` plus an optimal configuration and CP-SAT on identical tasks;
compare correctness, plan quality, latency, and model-construction cost. In parallel,
add the 5 Git merge tasks to the PDDL domain or mark merge coverage unsupported.

## Primary conclusion

The evidence supports the **simple deterministic planner** and a **real snapshot-search
advantage on the measured SQLite/Git suite**. Fast Downward ties the planner on the
encodable Git subset; OR-Tools, Mini-SWE-Agent, generalized goal translation, and
cross-system planning remain unverified. Phase 4 is a partial qualification, reported as
such.

No push or release; commit locally only.
