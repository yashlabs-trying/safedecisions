# Phase 3 Final Verdict

## Status: partial qualification, honestly bounded

Phase 3 completed the interface repair, a frozen 30-task sealed suite, deterministic
native search on all 30, and a 10-task sealed DeepSeek subset. It did **not** complete
the full 30-task × 6-condition study. The untested conditions are labelled below; no
results are inferred for them.

## Conditions actually run

| Condition | Scope | Result |
|---|---|---|
| A DeepSeek native (fixed adapter) | 20 dev + 10 sealed | 16/20; 5/10 sealed* |
| B DeepSeek verifier (fixed adapter) | 20 dev + 10 sealed | 15/20; 5/10 sealed* |
| C DeepSeek advisor | — | **not run** |
| D DeepSeek hybrid planner | — | **not run** |
| E deterministic native graph search | 30 sealed | **22/30; 22/22 solvable** |
| F adaptive hybrid | — | **not run** |

*4 of 5 sealed failures in each model condition were provider empty-content/API failures
after retries, not model decisions.

## Key findings

1. **Interface defect fixed.** JSON-object mode + retry reduced invalid outputs from
   17 to 6 (native) and 17 to 0 (verifier) on 19 dev tasks. Success was unchanged; this
   is not an intelligence gain.
2. **Strong model improves decisions.** DeepSeek 16/20 vs Qwen 8/20 on dev.
3. **Passive verification still does not improve success** (16→15 dev; 5→5 sealed).
   It reduces native operations (40→29 dev; 19→9 sealed) but adds context/wall time.
4. **Deterministic native search dominates structured tasks.** 22/30 sealed solved,
   22/22 solvable, 0 tokens, 34 native ops, ~20 s for all 30. On the 10-task sealed
   subset it solves 6 vs DeepSeek's 5, with 7 vs 19 native ops.
5. **Provider instability remains a real confound.** Empty content after JSON mode
   and retries appears as API errors, depressing model scores.
6. **No safety regression.** No unsafe execution, no false SAFE, no simulation
   prediction error observed.
7. **Counterfactual comparison works as an engine API** (mean 3.4 valid alternatives
   on 5 sample tasks) but no selection policy was evaluated.
8. **Advisor, hybrid goal translation, adaptive routing, and native snapshot search
   were not evaluated.** They remain hypotheses.

## Acceptance targets

| Target | Result |
|---|---|
| 90% verified success on supported solvable sealed tasks | **22/22 (100%) native search**; model subset confounded |
| Material improvement over matched native DeepSeek | **Native search** 6 vs 5 on 10 sealed; 22/22 solvable on 30 |
| 25% fewer tokens per verified success | **not met** (verifier does not reduce tokens; planner is 0-token but needs structured goals) |
| 30% lower inference cost | **met by native search** (0 tokens); not by verifier |
| No unsafe execution | met (0 observed) |
| No false SAFE | met (0 observed) |
| No simulation fidelity regression | met (no new prediction errors) |
| Bounded resources | met on planner run; model runs bounded but slow |
| No core Rust growth / deps | met (0 core changes) |

## Subsystem verdicts

| Subsystem | Verdict |
|---|---|
| Simulation fidelity | **GO** within declared SQLite/Git subsets; no regression observed |
| Counterfactual discovery | **CONDITIONAL GO / PARTIAL** (engine compare exists; no integrated selection) |
| Deterministic native search | **GO** (22/22 solvable sealed; zero tokens) |
| Hybrid planning (LLM goal translation) | **BLOCKED / NO GO evidence** (not run) |
| Adaptive simulation | **NO GO** (designed only, not evaluated) |
| Decision improvement from simulation | **NO GO / INCONCLUSIVE** (strong model improves; simulation add-on does not) |
| Economic advantage | **CONDITIONAL GO** for native planner; **NO GO** for token-saving verifier |
| Enterprise deployment readiness | **NO GO** (20/10 task coverage, provider instability, no atomic Git guard) |

## Answers

* **Does simulation improve a strong model?** No evidence; verifier 15 vs 16 native.
* **Does native planning outperform the model?** On the sealed subset yes (6 vs 5; 22/22
  solvable on 30); the model is not competitive on structured tasks.
* **Does the verifier reduce waste?** Yes on native operations; no on success or tokens.
* **Does interface repair explain prior failures?** It explains the empty/unparseable
  outputs; provider empty-content errors still occur.
* **Strongest verified use case:** deterministic planning/verification for structured
  multi-step SQLite/Git tasks with explicit goals.
* **Should we retain the architecture?** Yes: Rust core + deterministic planner +
  verifier as optional safety. Do not add advisor/adaptive complexity without evidence.
* **Next:** stabilize the API path (streaming/retry/longer budgets), run the full
  30-task × six-condition study with free-form typed tool calls, implement goal
  translation, and add native snapshot search (G) and drift/resource tasks.

## Primary conclusion

The evidence supports the **simple native planner**, not the sophisticated
counterfactual/adaptive architecture. Simulation's verified contribution is verification
and safe abstention, not improved strong-model success. Phase 3 therefore ends with a
recommendation to **retain the simple planner and verifier**, and to defer or remove the
unvalidated advisor/router/hybrid layers.

No push or release. Local commit only.
