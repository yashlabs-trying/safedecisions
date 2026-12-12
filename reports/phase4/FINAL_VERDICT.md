# Phase 4 Final Verdict

## Status: deterministic qualification completed on SQLite/Git; competitor tests partially completed

## Scorecard

| System | Attempted | Verified success | Correct abstain | Native ops | Wall | Tokens | Cost | Unsafe | False SAFE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A Phase 3 native planner (30 tasks) | 30 | **21** | 9 | **34** | **10.7 s** | 0 | $0 | 0 | 0 |
| A SQLite-only planner | 15 | **8/8 solvable** | 5/5 no-plan | **12** | **0.27 s** | 0 | $0 | 0 | 0 |
| B generalized planner | — | UNTESTED | — | — | — | — | — | — | — |
| C Fast Downward | 8 Git | **8/8** | 7 excluded | 14 | 20.6 s | 0 | $0 | 0 | 0 |
| D OR-Tools CP-SAT | 13 SQLite | **8/8 solvable** | **5/5 proved infeasible** | 12 | 1.39 s | 0 | $0 | 0 | 0 |
| E snapshot search (30 tasks) | 30 | **21** | 9 | 24,766 | 49.7 s | 0 | $0 | 0 | 0 |
| F Mini-SWE-Agent (local Qwen 0.5B) | 13 SQLite | **3/8 solvable** | 5/5 unsolved (not proof) | 45 model calls | 1,079 s | 22,252 | $0 local | 0 | 0 |
| G planner + DeepSeek translation | — | UNTESTED | — | — | — | — | — | — | — |

All **21/21 solvable** Phase 4 planner tasks were solved. Snapshot search matches all
21 after the Git worktree-preservation fix. CP-SAT matches the planner on every SQLite
task and proves all five impossible goals infeasible. Mini-SWE with a local 0.5B model
solves only 3/8 solvable SQLite tasks.

## Comparisons

* **Planner vs snapshot (30 tasks):** equal success (21/21 solvable); planner uses
  **34** real exploratory operations vs **24,766** (~728x fewer) and **10.7 s** vs
  **49.7 s** (~4.6x faster). Paired wins/losses are 0/0 with 21 ties.
* **Planner vs CP-SAT (13 SQLite tasks):** tie on correctness, plan length, and
  12 native operations. Product is **5.2x faster** (0.27 s vs 1.39 s) because CP-SAT
  model construction costs 0.62 s.
* **Planner vs Mini-SWE (13 SQLite tasks):** product **8/8** solvable vs Mini-SWE
  **3/8**; **0.27 s** vs **1,079 s**; zero tokens vs **22,252** tokens. Mini-SWE fails
  slot/ID grounding, FK ordering, and migration semantics.
* **Fast Downward:** on 8 encodable Git tasks, same success (8/8), same plan length,
  same 14 native ops, but ~7x slower end-to-end due to driver/translator overhead.
* **OR-Tools:** exact infeasibility proofs and tie on quality; encoder is SQLite-specific
  and 5.2x slower end-to-end on this small suite.
* **Mini-SWE-Agent:** real agent loop, SQL tool adapter, no unsafe writes; local model
  is the confound. DeepSeek/OpenCode Mini-SWE is **UNTESTED** absent a credential.
* **End-to-end model:** not run in Phase 4 for the product; prior DeepSeek verification
  did not improve success.

## Subsystem verdicts

| Subsystem | Verdict |
|---|---|
| Generalized goal translation | **NO GO / BLOCKED** (not implemented) |
| Native planning | **GO** (21/21 solvable new tasks) |
| Cross-system planning | **NO GO / BLOCKED** (not implemented) |
| Simulation fidelity | **GO** within SQLite/Git subset; no regression |
| Counterfactual exploration | **CONDITIONAL GO / PARTIAL** (engine compare; no policy) |
| Snapshot-search advantage | **GO on measured SQLite/Git subset** (728x fewer ops overall) |
| Competitive planning performance | **PARTIAL**: CP-SAT ties on SQLite; Fast Downward ties on 8 Git tasks; product wins efficiency |
| Agent execution efficiency | **NO GO vs Mini-SWE**: product 3,900x faster and 5 more solvable successes |
| Economic advantage | **GO** for zero-token deterministic planner; competitor model costs untested |
| Enterprise deployment readiness | **NO GO** |

## Three strongest verified advantages

1. Deterministic planner solves all solvable new tasks at zero model tokens with exact
   no-plan proofs (21/21 solvable; 5/5 SQLite infeasible).
2. **728x fewer real exploratory operations** than snapshot search at equal success
   (SQLite ~1,900x; Git ~70x).
3. **5/8 more solvable SQLite successes than Mini-SWE** and **~4,000x lower wall time**
   (0.27 s vs 1,079 s), with no unsafe writes.

## Three biggest weaknesses

1. CP-SAT/Fast Downward encoders are task-specific: Fast Downward covers 8 Git tasks;
   CP-SAT covers SQLite only; neither covers filesystem/service/cross-system tasks.
2. Mini-SWE was tested with a local 0.5B model, not DeepSeek; competitor behavior with a
   strong API model remains unknown.
3. Benchmark covers only SQLite/Git; goal translation and cross-system planning remain
   untested. CP-SAT scaling beyond 5x5 slots and horizon 2 is unproven.

## Most important bottleneck

**Representation/translation**, not search speed. The planner is cheap enough to beat
snapshot search and Mini-SWE on operations/wall time, while CP-SAT and Fast Downward tie
once encoded. Encoding unfamiliar systems and objectives into the IR (and competitor
formats) is the limiting capability.

## Components to remove/defer

* CP-SAT encoder (defer until it covers more than the fixed SQLite schema).
* Mini-SWE SQL adapter (experimental; local-model-only result).
* Advisor/adaptive/hybrid layers (never validated; do not integrate).
* Counterfactual selection orchestration (engine compare stays; no framework).

## Algorithms worth adopting

* CP-SAT as an optional exact/infeasibility and cost-optimization backend after a
  general schema encoder; it ties the planner on quality and proves infeasibility.
* Fast Downward as an optional heuristic backend after broader PDDL coverage; it ties
  on small Git tasks but has no demonstrated advantage yet.

## Smallest next engineering improvement

Generalize the CP-SAT/SQLite encoder to import schema/FK metadata instead of hardcoding
department/employee slots; run it on all 15 SQLite tasks plus a new parameterized
sealed subset. In parallel, repeat Mini-SWE with the same DeepSeek model once a
credential is available, preserving provider failures separately.

## Primary conclusion

The evidence supports the **simple deterministic planner** and a **real snapshot-search
advantage on the measured SQLite/Git suite**. CP-SAT ties on correctness but loses on
end-to-end efficiency at this scale; Mini-SWE fails on grounding and costs thousands of
tokens and seconds. No claim is made against a strong-model Mini-SWE, generalized goal
translation, or cross-system planning.

No push or release; commit locally only.
