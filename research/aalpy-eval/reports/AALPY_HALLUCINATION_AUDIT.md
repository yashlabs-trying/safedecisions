# Hallucination and Incomplete Knowledge Audit — Test G

## Definitions and method

For each case, 3,000 held-out episodes × 10 steps = 30,000 requested predictions, seeded action streams, independent environment execution, exact deterministic output comparison. `emitted` = model produced an output; `accepted` = emitted and accepted by the policy; `rejected` = no emission (missing transition or empirical-policy abstention).

- `raw hallucination rate = emitted wrong / emitted`
- `silent hallucination rate = accepted wrong / accepted`
- `acceptance coverage = accepted / requested`
- `detection recall = rejected-would-be-wrong / (rejected-would-be-wrong + accepted-wrong)`
- "complete" = AALpy-native behavior: any transition present in the hypothesis is emitted; missing transitions raise `KeyError` (counted unknown/rejected).
- "empirical" = research extension: accept only state-action pairs traversed in the original logged membership queries; reference model used to classify rejected decisions. Not native AALpy.

Stochastic systems are audited separately with distributional metrics.

Reproduce: `PYTHONPATH=. python experiments/exp_g.py`.

## Deterministic audit (`results/test_g_hallucination_audit.json`)

| Case | Kind | Raw | Silent | Coverage | Detection recall | Notes |
|---|---|---:|---:|---:|---:|---|
| `exact_hidden_after_three` | exact | 0.00000 | 0.00000 | 1.000 | n/a | 0 wrong / 30,000 |
| `exact_fs_v1` | exact | 0.00000 | 0.00000 | 1.000 | n/a | |
| `exact_sw_v1` | exact | 0.00000 | 0.00000 | 1.000 | n/a | |
| `exact_res_v1` | exact | 0.00000 | 0.00000 | 1.000 | n/a | |
| `underfit_hidden_after_seven` (1-state model vs 8 true states) | underfit hidden | 0.00090 | 0.00090 | 1.000 | 0.0 | silently wrong 27/30,000; structural error hidden by random held-out metric (critical accuracy 86.8% in Test E) |
| `underfit_rare_hidden_ten` (1-state vs 11 states) | underfit hidden | 0.00000 | 0.00000 | 1.000 | n/a | 0 errors in 30,000 random steps despite missing 10 states; critical accuracy 92.4% |
| `underfit_delayed_effect` (2-state vs 20 states) | underfit delay | 0.01113 | **0.01113** | 1.000 | 0.0 | >1% silent hallucinations; critical accuracy 64.3% |
| `underfit_dist_v3_cooldown` (6-state missing cooldown) | omitted mechanism | 0.00023 | 0.00023 | 1.000 | 0.0 | known length-5 cex never sampled in 30,000 predictions |
| `stale_polarity_model` (pre-drift model) | stale after drift | **0.60100** | **0.60100** | 1.000 | 0.0 | catastrophic silent hallucinations; no uncertainty signal |
| `incomplete_fs_drop_10pct` (13 transitions removed of 35) | incomplete | 0.00000 | 0.00000 | 0.7366 | n/a (reference exact; 7,902 unnecessary abstentions) | complete policy rejects missing transitions; empirical same 0.7366; reference-predicted outputs on rejected steps were correct, so rejections were false abstentions on random paths |
| `incomplete_fs_drop_50pct` | incomplete | n/a | n/a | 0.000 | n/a | 30,000 rejected (initial/needed transitions removed) |

- The empirical acceptance policy gave identical coverage/silent rates to complete acceptance on the full models because the saved L* membership-query logs traversed the observed transition set exercised by evaluation (100% in these runs); it is not a general uncertainty mechanism. On incomplete models, missing transitions reduce coverage (73.66% at 10% drop) and eliminate wrong emissions on those transitions, trading coverage for safety; 26.3% of requests were unnecessarily abstained relative to a reference model.
- **AALpy does not distinguish verified, observed, inferred, unobserved, or unsupported behavior.** Introspection found only `{characterization_set, current_state, initial_state, states}` on the Mealy model and `{output_fun, prefix, state_id, transitions}` on states (plus `is_accepting` for DFA etc.). No provenance/uncertainty/confidence/observation flags exist. Transitions absent from queries are still emitted by learned complete automata and have no justification boundary.
- Confidence intervals were not computed per small case; the large 30,000-prediction denominators give descriptive precision, but model construction used small seeds/samples and should not be over-interpreted as universal rates.

## Stochastic distributional audit

`run_stochastic_Lstar` on the faulty coffee-machine MDP, `automaton_type='smm'`, learned a 2-state `StochasticMealyMachine` (3 learning rounds, 2,000 learning queries, 5,977 learning steps, 0.01 s). Against 2,000 independent environment episodes of horizon 6 (126 compared word contexts):

- mean total-variation distance **0.00814**, median 0.0, max **0.1091**;
- mean absolute calibration gap **0.01306**.

Distributional prediction is good on average but has tails (max TV ~0.11); stochastic calibration and stopping are heuristic (`target_unambiguity`, resampling parameters), not guaranteed. Separate distributional metrics are required for stochastic systems and were not conflated with exact deterministic rates.

## Qualification status

- Silent hallucinations below 1%: **PASS for exact and nearly exact underfit models (0%–0.09%)**, **FAIL for underfit delayed effect (1.11%) and stale polarity model (60.1%)**; overall across the tested stress cases **FAIL**.
- Acceptance coverage 80%: 100% on complete-ish models but not meaningful because AALpy always emits; 73.7% on a 10%-incomplete hypothesis; overall unknown-environment coverage is not guaranteed. **PARTIAL/FAIL** for a meaningful coverage guarantee.
- Detection recall is 0 whenever a wrong model is complete over its alphabet because AALpy has no rejection/uncertainty mechanism. **FAIL for proactive uncertainty detection**.
- Critical caveat: random held-out accuracy can be ~99.9–100% while structural hidden behavior is wrong (threshold 7/10 and delayed-effect cases). Evaluation must include targeted distinguishing sequences, not only random episodes.
