# 04 — Unfamiliar Construction Failures

## Budget-500 E failures (11 of 36; 25 successes)

| Env | Category / split | Primary earliest failure | Error | Selected latent? | Causality |
|---|---|---|---|---|---|
| p21_cnt_dev_bonus | hidden_counter dev | failed_to_recognize_missing_state | — | none | Visible state monotonic; continuous De Bruijn path never revisits same visible (state, action), so `need_state` never set; hypothesis search never invoked. Observable claim effect would depend on hidden threshold; even oracle hypothesis never triggered. |
| p21_cnt_ho_phase | hidden_counter holdout | failed_to_recognize_missing_state | — | none | Same trigger failure; monotonic visible value; informative root branches can trigger need_state (audit diagnostic D) but wrong init/effect still fails. |
| p21_cnt_ho_balance | hidden_counter holdout | computational_budget_exhausted | RunTimeout 2.5 s | none | Need-state recognized at 20/hypotheses at45; candidate fitting too expensive at 2.5 s cap. 30 s retry still fails at 8.4–8.5 s (h80 8.75%) -> also candidate/effect/validation problem. |
| p21_mode_dev_router | internal_mode dev | adopted_latent_contradicted_rollback | — | none final | Adopted latent later contradicted/rolled back; mode-dependent delta with clamp observed effect not fit robustly at budget (Experiment A/B/E: fails with full state/oracle latent; expanded grammar fixes it -> observed effect grammar). |
| p21_mode_ho_accum | internal_mode holdout | validated_hypothesis_failed_heldout_fidelity | — | counter_inc_reset proxy (validated=true) | Premature validation accepted simpler counter proxy; wrong latent family; h80 91.25%, h1000 acc96.4% (not complete); validation sequences insufficient. |
| p21_inter_dev_flags | interacting_hidden_variables dev | incomplete_discovery (KeyError 53) | KeyError | none | Deferred-candidate stale latent-map KeyError; two flags correct family in library; implementation crash prevented discovery. Diagnostic fixed wrapper + timeout succeeds. |
| p21_inter_ho_flagsxor | interacting_hidden_variables holdout | competing_hypotheses_behaviorally_equivalent_on_probes (KeyError 55) | KeyError | none | Same KeyError bug; two_flags correct family available but crash/selection stopped. Diagnostic fixed wrapper succeeds. |
| p21_amb_dev_randomgate | ambiguous_unidentifiable dev | environment_fundamentally_unidentifiable_or_stochastic | — | none | Stochastic acceptance; no deterministic predictive state. D/E still emit partial predictions (false-SAFE 20). Correct refusal not detected. |
| p21_amb_dev_randomflip | ambiguous_unidentifiable dev | environment_fundamentally_unidentifiable_or_stochastic | — | none | Stochastic flip; correct refusal missing; false-SAFE 70. |
| p21_amb_ho_randomnoise | ambiguous_unidentifiable holdout | environment_fundamentally_unidentifiable_or_stochastic | — | none | Stochastic p=0.35 gate; correct refusal missing; false-SAFE 14. |
| p21_ctrl_dev_door | negative_control_observable dev | failed_to_recognize_missing_state | — | none | Fully observable control; E incremental partial model/gating misses rare transition boundary (h80 91.25%, h1000 accuracy99.3%, halluc0.7%); not a hidden-state failure. |

## Lower budgets (5–100)

Failures at budgets 5–10 are entirely **insufficient observations/budget**: genuine hidden discovery 0/27 at 5 and 10; 3/27 at20; 10/27 at50; 15/27 at100. At 20 actions, 24 censored failures include 6 failed recognition, 8 premature validation/equivalence, 5 competing/equivalent selections, 2 no fresh sequence, 1 validation failure, 1 no candidate, etc. At 50, 17 censored; at 100, 12 censored. These are not all "hidden-state impossible"; they reflect warm-up (45 actions) and hypothesis/validation cost plus insufficient distinguishing experiments.

## Classify by earliest incorrect assumption (audit taxonomy)

| Classification | Affected budget-500 E cases | Notes |
|---|---|---|
| Insufficient observations | 0 at budget500 direct; dominant at 5–20 | De Bruijn exploration + warm-up; no discoveries ≤10 |
| Incorrect observable-state abstraction | 2 (cnt_bonus, cnt_phase) | Monotonic visible value fails same-context trigger; missing latent state not recognized |
| Missing latent state | 7 deterministic failures (2 recognition + balance timeout + mode router rollback + mode accum wrong proxy + 2 inter crashes) | Secondary: most share validation/selection or bug |
| Incorrect latent-state initialization | 0 confirmed primary in original E500; seen in informative diagnostic (`cnt_phase` selected init0 vs true1) | Validation missed initialization |
| Incorrect latent update rule | mode gate/four, mod accum5 selected wrong family proxy; mode_router effect grammar | Wrong family selected/overfit |
| Missing mathematical primitives | mode_router observed clamp/delta effect; potentially mode/counter threshold effects | Experiment E expanded synthesis fixes mode_router only |
| Inadequate hypothesis generation | 0 for tested families except modes represented by simple counter proxy | Library covers families; selection is issue |
| Incorrect hypothesis elimination/validation | mode_ho_accum, mode gate/four, mod_accum5, delay/prev value overfit; 7 pass80 fail1000 | Premature acceptance of short-horizon-equivalent proxies; shortest distinction 6–11 actions > max probe4 |
| Inefficient experiment selection | all wrong proxies | Generic probe cache length≤4 cannot generate needed 6–8 action experiments |
| Incorrect rule composition | interacting flag cases (KeyError bug); flag+counter successes otherwise | Composition is interleaved with crash/validation |
| Premature validation | 7 pass80/fail1000 + mode_ho_accum | Validation suite 3 short sequences; no long-horizon/uniqueness certificate |
| Implementation crash | 2 interacting flags at budget500 (24 runs across budgets) | KeyError stale deferred latent map |
| Computational timeout | 1 budget500 E (balance; 4 D/E at250/500; 10 overall) | Not sole cause for balance/mode router (30s retries still fail) |

## Denominator and baseline comparison

Original 36-env benchmark at budget500: E 25/36 construction success; A/B/C 6/6/5. Failures are concentrated in hidden mechanisms (7 of 27 deterministic hidden fail at E budget500) plus stochastic refusal/control boundary. The failure is **not** an inability to execute models: exact reference models and full-state oracle produce 100% exact 1000-step trajectories for all 27 deterministic hidden envs. The earliest incorrect assumptions are (i) that short visible-context consistency suffices to trigger latent need and validate latent dynamics, and (ii) that a few short fresh probes certify a hypothesis across longer/boundary trajectories.
