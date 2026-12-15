# 11 — Uncertainty and Refusal on Ambiguous/Stochastic Environments

## Observed failure

Original benchmark has 3 fundamentally ambiguous/stochastic environments (`randomgate`, `randomflip`, `randomnoise`), 21 runs per config across budgets (3 at budget500). D/E **correct whole-model refusal 0/21** (A 14/21, B 16/21, C 0/21). At budget500 E emits predictions on all 3 ambiguous envs: coverage 65.27%, accuracy 61.8%, silent hallucination 5.31%, 104 false-SAFE accepted predictions, 0 correct refusals. Phase21's own report notes 2,137 D/E false-SAFE across all ambiguous runs.

## Why the system does not recognize ambiguity

1. **Deterministic templates fitted to stochastic behavior.** The hypothesis library contains only deterministic updates/effects; when evidence conflicts, candidates are eliminated, but the visible partial model still has action rules marked `SURVIVED` on a subset/aggregate of finite evidence. `GatedModel` emits available actions even without a validated latent model.
2. **No uncertainty representation / confidence calibration.** Statuses are ternary (`SURVIVED`, `INSUFFICIENT`, `CONTRADICTED`); there is no residual variance, likelihood, posterior over hypotheses, or stochasticity flag. Validation failures produce no calibrated abstention threshold.
3. **Premature commitment / local candidate validation.** Same-context stochastic conflicts may trigger hypothesis search, but no deterministic candidate fits all evidence; final visible rules are still judged on finite fit and emitted. `validated_latent_discovery=false` does not imply whole-model UNKNOWN at prediction time.
4. **Incorrect confidence gating rule.** An action is gated only if `action_status[label] != "SURVIVED"`; if contradictions are spread across different observed states/actions or stochastic events are not repeated in identical context, each action rule remains `SURVIVED` despite residual inconsistency. There is no model-level consistency/coverage check.
5. **Unbounded extrapolation.** Even when stochasticity is recognized on some examples, the model extrapolates deterministic accepted outcomes to new states; no out-of-scope detection.
6. **Randomness vs missing state not distinguished.** Both appear as same-observation/action outcome variation. The pipeline tests deterministic latent explanations; when none fit, it does not convert residual nondeterminism into a probabilistic/UNKNOWN result; it falls back to visible rules.
7. **Multiple indistinguishable mechanisms / initial-state ambiguity:** validation suite short; residual mismatch may be attributed to an underfit rule rather than unidentifiability.

## Is probabilistic prediction an alternative?

A qualified probabilistic model (e.g., estimated P(accepted) with confidence intervals, or declared stochastic transition distribution + calibrated abstention) is appropriate only when samples support stable probabilities. Phase21 has zero probabilistic representation; adding a probability model without active calibration risks overconfident probabilities. For the API V1 target, unsupported deterministic accepted predictions are unacceptable: either a calibrated probabilistic output with declared uncertainty, or UNKNOWN/refusal.

## Accuracy–coverage tradeoff

| Strategy | Coverage | Accuracy (all steps) | Silent hallucination | Correct whole-model refusal (ambiguous) |
|---|---:|---:|---:|---:|
| E budget500 original | 93.37% | 81.35% | 12.88% | 0/3 (0/21 all budgets) |
| A budget500 | 86.11% | 54.68% | 36.50% | 3/3 (14/21 all) |
| B budget500 | 90.66% | 58.20% | 35.80% | 3/3 (16/21 all) |
| Diagnostic monitor: abstain non-validated hidden/ambiguous | 75.00% | 74.65% | 0.46% | (would abstain ambiguous; diagnostic only) |
| Trivial blanket refusal | 0% | — | n/a | would count refusal but zero construction/success; not credited |

Blanket refusal cannot masquerade as improved accuracy: our primary construction/genuine discovery metrics require complete emitted/exact schedules (success zero under refusal). The diagnostic monitor gets high precision (26,875/27,000=99.54%) but loses 18.4 pp coverage and would abstain whole hidden envs; it is a calibration diagnostic, not a solution. A good system must combine uncertainty/probabilistic models with active distinguishing experiments and calibrated UNKNOWN only when evidence truly identifies nondeterminism/insufficiency.
