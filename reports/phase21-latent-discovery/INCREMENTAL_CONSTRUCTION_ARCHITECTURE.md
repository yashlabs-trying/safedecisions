# Incremental Construction Architecture

## Implementation map

New experimental modules (branch `research/phase21-incremental-latent-discovery`, baseline Phase 20 results `d0c3713`, frozen commit `75b0fa4`):

- `phase21/worlds.py`: 36-env benchmark and black-box `ObservedAdapter` (full-state snapshots for fair exploration; only observed prefix returned).
- `phase21/hypotheses.py`: compact generic latent-hypothesis library (no action-name/id/category hardcoding).
- `phase21/engine.py`: incremental partial-model constructor (C), contradiction-driven latent hypothesis engine (D), information-gain experiment selector (E); A/B delegate to frozen Phase20 implementations.
- `phase21/evaluate.py`: independent 1000-step strict-open-loop evaluator.
- `phase21/run_experiment.py`: 1,260-run driver, cost accounting, timeout/censoring, raw JSON/JSONL output.
- No production `phase17/` or Rust core changes.

## Learning cycle as implemented

1. **Observe unfamiliar environment.** One reset/observe; obtain randomized action labels and observed tuple; record root snapshot.
2. **Construct smallest useful partial model.** Explore a small initial set (up to min(4, n_actions) actions), fit observed-only action rules from observed transitions; update only dirty actions.
3. **Generate candidate states/actions/rules/constraints.** Current observed variables + per-action preconditions/effects synthesized by Phase17 bounded expression learner; no hidden variables until justified.
4. **Aggressively attempt to disprove.** De Bruijn order-4 continuous exploration (every 4-action word for ≤3 actions: 19 actions for 2 actions, 84 for 3 actions) plus generic probe sequences; predictions compared to real outcomes; same-visible-state/action outcome conflicts recorded as need-state evidence.
5. **Identify earliest contradiction.** First prediction mismatch (`first_contradiction_action`) and first same-observed-context conflict (`need_state_recognized_action`) recorded separately in attempt metrics/traces.
6. **Generate hypotheses explaining contradiction.** For D/E once need-state is recognized and a warm-up action threshold is reached, evaluate the generic latent library on current evidence (logical consistency + fast simple precondition filter).
7. **Introduce candidate hidden state variables.** Each hypothesis specifies boolean flags, finite modes, integer/capped counters, previous-action flags, pending+timer delay state, modular cycles, or two-variable combinations, with initial values and deterministic update expressions.
8. **Discover update mechanisms.** Updates are explicit candidate expressions (e.g., toggle, increment/reset, capped increment, modulo cycle, timer countdown); observed action rules are re-synthesized over visible+latent variables by bounded expression synthesis.
9. **Execute targeted experiments.** Each candidate is tested on real sequences; D selects the first distinguishing sequence (shortest deterministic order); E selects the sequence maximizing expected hypothesis-elimination information gain per real action. A fresh validation suite of up to 3 sequences tests a surviving candidate while its model is frozen.
10. **Eliminate incorrect hypotheses.** Every attempt is logged (`raw/hypothesis_attempts.jsonl.gz`) with family, parameters, initial values, action index, outcome (`inconsistent`, `fit_failed`, `consistent_candidate`, `consistent_deferred`, `eliminated_by_evidence`, `eliminated_by_experiment`, `eliminated_by_validation`, `validated`).
11. **Independently validate remaining mechanisms.** Candidate must predict fresh real sequences exactly; after validation evidence is added, it is refitted and adopted only if it still fits all evidence. On later contradiction an adopted latent model is rolled back and hypotheses are retried.
12. **Expand the environment.** After adoption (or in C without latent), exploration/validation continues through remaining probe sequences/actions; predictions use the latent/partial model.
13. **Retest interactions with previously validated mechanisms.** Continued exploration/probes exercise action ordering/composition; contradictions trigger rollback and re-evaluation. For C, only the affected action rule is refitted; unaffected validated action rules are preserved.
14. **Repeat until budget cap / timeout.**

## Incremental partial-model behavior (C vs B vs D/E)

- **B (Phase20):** 50% hybrid exploration then full-world re-synthesis at stage boundaries after aggressive falsification probes.
- **C:** maintains per-action `ActionRule` objects. On a new transition it predicts first; if prediction matches, existing rules are preserved. Only when a rule is missing, contradicted, or a same-context conflict occurs does it refit that action's rule from only that action's evidence (`_refit_dirty_actions`), reassemble/compile the partial model, and recompute per-action statuses. Per-action status `SURVIVED` allows predictions; missing/unresolved/contradicted actions are gated as `INSUFFICIENT`/`CONTRADICTED` (UNKNOWN/abstain). C never introduces latent variables, so genuine hidden discovery is zero by construction.
- **D/E:** same partial visible model during early exploration; when same-context contradictions are recognized it switches to hypothesis generation and candidate models. Candidate models preserve all validated evidence; observed rules are re-synthesized only as needed for the candidate; adopted latent models are refitted after new evidence and rolled back on contradiction. The implementation does not rewrite the entire environment after every new transition: only dirty visible actions are refitted during exploration, and the latent hypothesis search is triggered by recognized need-state contradictions.

## Construction milestones (actual progression, not pretended environment total)

Milestones are conceptual and logged relative to known/validated interfaces rather than a ground-truth complexity:

- **Early partial (<20%):** initial alphabet/partial rules; no latent variable; predictions often abstain/are sparse. Budgets 5–10 produce zero genuine hidden discoveries.
- **~20–40%:** De Bruijn exploration covers most 4-action patterns; same-context contradictions recognized; first hypotheses generated at warmup (`first_hypothesis_action` median 10 at budget20, 25 at50, 45 at≥100); first genuine discoveries at 20 actions (3/27).
- **~40–80%:** targeted experiments eliminate coarse hypotheses; validated latent model for easiest families (boolean flags, delay timers, capped counter, previous-action strike) and partial modular/interacting; 10/27 discoveries at50, 15/27 at100.
- **~80–100%:** expansion/rollback/retry reaches harder previous-action/mode/modular/interacting cases; 17–20/27 at250–500 depending config, with residual failures from validation overfit, same-context non-detection, timeouts, and implementation KeyError bug.

The reported `construction_attempts` are working-model revisions, not the abstract milestone percentage; progress is also expressed by the discovered/validated mechanism count per budget.

## Independence and evidence use

- Every probe/validation action is a real environment observation; model consistency alone is never accepted as evidence. Candidate models are tested on fresh sequences not already observed from root (`observed_histories`/`executed_sequences` guard).
- Held-out evaluation uses an independent 1000-action schedule per environment from a fresh world, strict open-loop; never used to construct/validate during discovery and never resynchronized.
- Hidden ground truth never enters the adapter/mechanisms; only observed prefix is returned. The benchmark harness uses category/split only after discovery for aggregation and evaluation.

## Known implementation defects/limits observed in frozen run

- **Deferred-candidate stale latent map:** deferred consistent hypotheses stored latent node maps computed before later nodes were created; later fitting with new node IDs raised 24 `KeyError` records (internal mode/modular/interacting). This lowered D/E success on those families and is reported as an implementation bug, not hidden-state impossibility.
- **Validation too weak:** fresh validation with up to 3 short generic sequences sometimes accepts a simpler wrong proxy that fits finite evidence but fails held-out open loop (e.g., latch `prev_action_flag`, mode gate `counter_inc_reset`). Genuine success requires 80-step heldout complete, exposing many; strict 1000-step exposes more.
- **Information-gain benefit limited:** with few candidate survivors E and D produce identical choices; E slightly better at budget500 but more expensive/timeouts at 250.
- **Stochastic worlds:** no explicit UNKNOWN/stochasticity gate; visible partial model can still emit false-SAFE predictions.
