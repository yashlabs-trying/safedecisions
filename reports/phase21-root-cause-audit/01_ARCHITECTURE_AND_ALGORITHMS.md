# 01 — Current Discovery Architecture and Algorithms

## Pipeline (frozen Phase21, `phase21/`)

```
env.observe/execute
  -> ObservedAdapter (black-box; full-state snapshots for restore, observation prefix only)
  -> IncrementalConstructor._init/_explore_one (De Bruijn order-4 stream + generic probe cache)
  -> partial observed model: per-action ActionRule fit (Phase17 synthesize_expression) only when dirty
  -> predict vs actual on each real transition; same-(observed_before,action) conflict -> need_state
  -> [D/E] IncrementalConstructor._generate_hypotheses (compact library, consistency filter, fast bool prefilter)
  -> candidate model fit over visible+latent variables; explicit latent update expressions
  -> _choose_sequence / targeted experiments (D: first distinguishing; E: info gain per action)
  -> _refit_candidates on new evidence; elimination/refit
  -> _validate_candidate (up to 3 short fresh sequences, candidate frozen) -> _adopt_candidate (rollback on later contradiction)
  -> expand exploration/validation to budget; final refit
  -> strict open-loop evaluation outside discovery (1000-step schedule, no resync)
```

## Component audit

| Component | Algorithm / inputs | Output | Assumptions / manual knowledge | Files / functions | Complexity / failure behavior |
|---|---|---|---|---|---|
| Interface adapter | `ObservedAdapter` over `BenchmarkWorld`: reset/observe/execute/snapshot/restore, counters | Observed prefix `v0..vN`, outcomes, full-state snapshots | Environment protocol, deterministic snapshots; snapshot includes hidden state | `phase21/worlds.py`, `phase20/worlds.py:ObservedAdapter` | O(1) per action; counts actions/observations/resets/snapshots separately; hidden state never returned |
| Observation abstraction | Flat tuple of scalar ints/bools; no derived/entity/latent variables initially | `v0..vN` | Observed tuple is complete Markov state; fixed tuple length | `phase21/engine.py:_init`, `_assemble_visible_model`, `_fit_action_visible` | Linear in variables; fails by overfit/contradiction, no storage/discovery of entity/latent structure |
| Aggressive falsification/base exploration | Phase20 B/C strategies: alphabet/De Bruijn/probe sequences, boundary/untried alternatives; A/B delegate to Phase20; C/D/E use path-aware incremental loop | Real transitions/evidence/log | Deterministic transitions; action semantics opaque | `phase20/mechanisms.py`; `phase21/engine.py:_next_exploration_action,_explore_one` | De Bruijn order 4 length19 (2 actions)/84 (3 actions), larger for 4; fixed probe cache max_len4 |
| Partial increment model (C) | Per-action dirty refit; preserve unaffected rules; gate non-SURVIVED actions | `LearnedWorldModel` visible-only + per-action statuses | Only affected action changes; status fit to observed evidence | `phase21/engine.py:_fit_action_visible,_refit_dirty_actions,_refresh_visible_statuses` | Refit synthesis cost can be high; never introduces latent state; coverage collapses when conflicts gate actions |
| Contradiction detection | Compare model prediction to real outcome; same observed before/action outcome consistency map | counterexample trace, first contradiction, need_state signal | Same observed state/action must have same outcome for Markov visible model | `_record_outcome`, `_update_same_context` | O(1); misses hidden-state need when visible state is monotonic (counters) because same visible state never repeats |
| Latent hypothesis generation | Generic families for flags/counters/modes/delay/previous-action/two-variable combos; enumerates action choices/constants/initials | `LatentHypothesis` objects (family, params, initial, update expressions) | Deterministic hidden state; compacts library; observed effects fit by bounded Phase17 expressions; fast precondition class | `phase21/hypotheses.py:generate_hypotheses`; `phase21/engine.py:_generate_hypotheses,_hypothesis_consistent,_fit_pool_batch` | 140/408/864 candidates for 2/3/4 actions; logical consistency O(nodes) each; deferred stale latent map KeyError bug |
| Candidate model fitting | Replay latent updates along node tree; augment states; synthesize pre/effects over visible+latent; explicit latent update AST | `LearnedWorldModel` with latent vars + action statuses | Deterministic update; simple boolean precondition expressible in fast filter; only top 4 consistent candidates fitted per batch | `_node_latents`, `fit_latent_candidate`, `_fast_bool_expr` | Dedup examples + max_depth4; wrong candidates usually rejected fast; observed effect tree overfit possible |
| Experiment selection | D: first shortest differentiating unexecuted generic sequence; E: max info gain per action among candidates; single candidate: differs from visible; validation: up to 3 fresh short sequences | Real sequence(s) | Only sequences in generic cache (`_probe_sequences`, max_len4) or first unexecuted random | `_choose_sequence`, `_validate_candidate`, `_execute_sequence` | Sequences length≤4; cannot distinguish mechanisms whose shortest counterexample length 6–8 (found in audit); info gain limited when candidate pool size 1 |
| Validation / adoption | Candidate model frozen during fresh short suite; evidence added; refit; adopt if still fits | `validated_latent_discovery` flag/model | Short fresh sequences sufficient certificate; no uniqueness/equivalence check; no long-horizon certificate | `_validate_candidate`, `_adopt_candidate`, `_refit_candidates` | Accepts wrong proxies; mutable `validated_latent_discovery`, gate statuses independent of model content; no content hash/scope enforcement |
| Simulation | Phase17 Python `LearnedWorldModel.step`; GraphIR serialization via `compile_graph_ir()`; Rust core unchanged | Observed preds/outcomes | Deterministic transition semantics; latent vars carried in state; no resync during rollout | `phase17/model.py`, `phase17/expr.py`, `phase21/evaluate.py` | Exact for correct model; no numerical/error accumulation observed (exact reference 1000/1000) |
| Evaluation | Independent 1000-step action schedule from fresh worlds; truth-resync never used for open-loop | transition/complete horizon metrics | Strict open-loop = model state only | `phase21/evaluate.py`, `phase21/run_experiment.py` | One schedule/env/budget; seeded; verification cost separate; no feedback into discovery |

## Information discarded / manually supplied / discovered

- **Discarded:** full hidden ground truth (not exposed), history except node path used for latent replay, non-Markov action/state aliases not represented unless latent added, candidate models outside top 4 consistent fitted per batch, deferred candidate latent maps stale (bug), all observed sequences beyond generic cache in experiment planning.
- **Manually supplied:** flat scalar observation type assumption, action interface opaque strings, compact latent template families and update forms, max probe length=4, candidate ordering/limits (4 fitted models), fast simple boolean precondition class, validation suite size 3, per-run 2.5 s cap, warm-up schedule.
- **Automatically discovered:** types/observed action rules, per-action preconditions/effects, latent family parameters and initial values, latent update expressions, observed effects over augmented state, candidate elimination via real evidence, selected hypothesis, validation status.

## What Phase21 added over Phase20

Phase20 B (aggressive falsification) only fit visible-state rules and gated contradicted actions; C added incremental partial updates but no new state. Phase21 adds: (1) path-aware history nodes for latent replay; (2) a compact latent-state hypothesis library with explicit update expressions; (3) same-context contradiction trigger and hypothesis generation; (4) targeted experiments and refitting; (5) independent validation/adoption and expansion; (6) information-gain experiment selection (E). It still uses Phase20's GatedModel/per-action status convention and Phase17's bounded expression learner, which is where observed-rule overfit and certificate/uncertainty issues persist.

## Computational complexity

- Candidate generation: O(#hypotheses × nodes × accepted-variable-arity) for logical consistency, ~O(N) per hypothesis; 140–864 candidates; successful runs check median ~409–615 (max 2,043).
- Candidate model fitting: only ~4 per batch; Phase17 synthesis cost dominates when many consistent candidates; empirical full benchmark 211.5 s / 1,260 runs; diagnostic timeouts 10 at 2.5 s cap.
- Real actions: ≤500/run; median 18–70 actions to successful validation by budget; no discovery at 5–10.
- Memory: compact ASTs/evidence; process RSS ~56 MB.
