# Phase 4 Final Verdict

## Status: deterministic qualification completed; competitor/model track incomplete

## Scorecard

| System | Attempted | Verified success | Correct abstain | Native ops | Wall | Tokens | Cost | Unsafe | False SAFE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A Phase 3 native planner | 30 | **21** | 9 | **34** | **10.7 s** | 0 | $0 | 0 | 0 |
| B generalized planner | — | UNTESTED | — | — | — | — | — | — | — |
| C Fast Downward | — | UNTESTED | — | — | — | — | — | — | — |
| D OR-Tools CP-SAT | — | UNTESTED | — | — | — | — | — | — | — |
| E snapshot search | 30 | 13 (SQLite 8/8 solvable) | — | 26,718 | 181.2 s | 0 | $0 | 0 | 0 |
| F Mini-SWE-Agent | — | UNTESTED | — | — | — | — | — | — | — |
| G planner + DeepSeek translation | — | UNTESTED | — | — | — | — | — | — | — |

All **21/21 solvable** Phase 4 planner tasks were solved. The snapshot baseline is valid
for SQLite and incomplete for Git.

## Comparisons

* **Planner vs snapshot (SQLite, valid):** equal success (8/8); planner uses **12**
  exploratory operations vs **23,227** (~1,900× fewer). This is the strongest measured
  simulation advantage.
* **Planner vs snapshot (Git):** snapshot adapter incomplete; no claim.
* **Fast Downward / OR-Tools:** built/smoke-tested, but no task encoding; no comparison.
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
| Snapshot-search advantage | **CONDITIONAL GO** (strong SQLite; Git untested) |
| Competitive planning performance | **UNTESTED** (no FD/OR-Tools encoding) |
| Agent execution efficiency | **UNTESTED in Phase 4**; prior verifier waste reduction only |
| Economic advantage | **CONDITIONAL GO** for zero-token planner; not vs competitors |
| Enterprise deployment readiness | **NO GO** |

## Three strongest verified advantages

1. Deterministic planner solves all solvable new tasks at zero model tokens.
2. On SQLite, ~1,900× fewer real exploratory operations than snapshot search at equal
   success.
3. Small, offline, reproducible engine with no core growth or new dependencies.

## Three biggest weaknesses

1. No PDDL/CP-SAT encoding; cannot substantiate Fast Downward/OR-Tools comparisons.
2. Benchmark covers only SQLite/Git; no filesystem, service, cross-system, or
   adversarial categories.
3. Git snapshot adapter is incomplete; goal translation and cross-system planning are
   untested.

## Most important bottleneck

**Representation/translation**, not search speed. The planner is cheap; encoding
unfamiliar engineering systems and objectives into the IR (and into competitor formats)
is the limiting capability.

## Components to remove/defer

* Snapshot Git adapter (experimental; fix or remove).
* Advisor/adaptive/hybrid layers (never validated; do not integrate).
* Counterfactual selection orchestration (engine compare stays; no framework).

## Algorithms worth adopting

* Fast Downward as an optional optimal/heuristic backend after a PDDL encoder.
* OR-Tools CP-SAT as an optional resource/scheduling backend after a model encoder.
Do not integrate either into the core until a fair task-level comparison exists.

## Smallest next engineering improvement

Encode **one SQLite task family** into PDDL and run Fast Downward's `lama-first` and an
optimal configuration on the same 15 SQLite tasks; compare correctness, plan quality,
latency, and model-construction cost. In parallel, fix the Git snapshot clone adapter
or mark Git snapshot comparison unsupported.

## Primary conclusion

The evidence supports the **simple deterministic planner** and a **real SQLite
simulation advantage**. It does not support claims against Fast Downward, OR-Tools,
Mini-SWE-Agent, generalized goal translation, or cross-system planning. Phase 4 is a
partial qualification, reported as such.

No push or release; commit locally only.
