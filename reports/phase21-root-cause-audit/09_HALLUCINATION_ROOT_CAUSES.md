# 09 — Silent Hallucination Root Causes

## Denominators (E budget 500, original 36 envs)

- 36,000 total strict open-loop steps (36×1000).
- 33,614 predictions emitted (93.37% useful coverage).
- 4,328 wrong emitted predictions → **12.88% silent hallucination**.
- Of 26,091 emitted accepted=True predictions, 3,158 wrong → **12.10% false-SAFE equivalently wrong-accepted rate**; accepted accuracy 87.90%.
- Overall step accuracy 81.35% (29,285/36,000 exact); B: 58.2%, A: 54.7%.

## Classification of false-SAFE (accepted wrong) predictions by primary root cause

| Confirmed primary cause | Count | % of 3,158 | Example envs | Mechanism / evidence |
|---|---:|---:|---|---|
| Missing latent state / wrong visible model | 2,939 | 93.07% | cnt_dev_bonus 495, cnt_ho_balance 508, cnt_ho_phase 501, inter_dev_flags 667, inter_ho_flagsxor 655, mode_dev_router 113 | No latent variables produced (trigger miss, timeout, KeyError); visible-only rules fit finite evidence but accepted wrong actions on hidden-dependent transitions. |
| Environment behavior outside deterministic validated scope (stochastic) | 104 | 3.29% | amb_randomgate 20, randomflip 70, randomnoise 14 | Stochastic outcomes; no deterministic model can predict; no UNKNOWN gate/refusal. |
| Incorrect latent-state proxy (wrong family) | 56 | 1.77% | mode_ho_accum 36, mod_ho_accum5 17, mode_ho_four 3 | Selected counter proxy vs true mode/modular dynamics; validated=true; residual wrong accepts. |
| Observed rule synthesis/boundary overfit under correct latent family | 55 | 1.74% | prev_ho_pair 37, flag_dev_gate 10, delay_ho_burst 5, delay_dev_double 3 | Latent dynamics correct but observed effect/precondition trees overfit limited values; short-horizon validation accepts. |
| Wrong observable rule on control | 4 | 0.13% | ctrl_dev_door 4 | Fully observable, no hidden state; rare boundary in learned rule despite 1000-step high accuracy. |
| Numerical / execution error | 0 | 0% | — | Exact reference models 27/27×1000; Rust core unchanged/sound. |
| Incorrect initial hidden state as sole cause | 0 confirmed primary | 0% | (informative diagnostic cnt_phase selected init0 vs1; not in frozen E500 false-SAFE) | Validation misses initial-state differences; overlaps proxy/validation. |

**Overlapping causes:** all **111** false-SAFE predictions in models with `validated_latent_discovery=true` are simultaneously **invalid validation certificate** failures (overlap: proxy56 + boundary/effect55 =111; 3.51% of false-SAFE). All 4,328 wrong emitted predictions include rejected-accepted-state errors beyond accepted false-SAFE. Untested rule interaction is not separate from the above (interacting failures were missing latent/KeyError); uncertainty propagation failure is the underlying pathway for all wrong accepted decisions, but counted once as primary above.

## Trace to originating mechanisms (examples)

- `mode_dev_gate`: learned `counter_inc_reset` pre `(h==1 || h==4)`; mode cycle K3 accepts when m==1; after 7 turns selected h7 rejects/accept differently at step8; validation never tested 7 repeated turns.
- `flag_dev_gate`: press pre `h0` omits `v0<5`; after pulse+5 presses x=5, model still accepts press, generating wrong accepted/state predictions (10 false-SAFE).
- `prev_ho_pair`: `use` effect formula is a decision tree over observed v0; after 6 actions values exceed trained branches; 37 false-SAFE.
- `delay_double/burst`: timer state is correct; `v0` effect learned `(if v0 != 0 then 1 ...)` instead of increment; second burst starts at v0=1 -> accepts/predicts 1 instead of2; few false-SAFE (3/5).
- `cnt_bonus/phase/balance`: no latent variables; visible rule for claim/collect/fire mispredicts accepted outcomes on hidden thresholds; hundreds of accepted wrong predictions.
- `ctrl_dev_door`: observable rule omits a rare guard; 4 false-SAFE despite no hidden mechanism.
- Stochastic ambiguous: deterministic visible model accepts with wrong gaps; 104 false-SAFE; `correct_refusal=0`.

## Why these are silent

The gate emits whenever an action rule is `SURVIVED` (fits observed evidence). A wrong rule can be consistent with all real transitions collected during discovery and short validation; the system has no independent certificate/uncertainty measure marked at prediction time. Hence errors are emitted with accepted=True and no warning.
