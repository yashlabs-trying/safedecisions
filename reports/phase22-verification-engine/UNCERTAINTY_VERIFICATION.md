# Uncertainty Verification

## Implementation (Layer 6; configs E/F, ablation BU)

- `Certificate`/`CertifiedGate` in `phase22/engine22.py`: uncertainty flags + per-action uncertain set.
- When uncertainty layer is enabled, after construction/verification:
  - If no validated latent model and need-state was recognized: uncertainty reason `unresolved_hidden_state_need_actions`; actions implicated in same-observed-context conflicts (e.g., stochastic `try`/`flip`; counter-trigger `claim`) are marked `uncertain_actions` and abstained; other actions remain emitted if base gate emits.
  - If model fails to fit all observed evidence or verification failed: global or model reason `model_does_not_fit_evidence` / `verification_unresolved`.
  - If latent adopted and validated and fits evidence: no uncertainty; certificate issued. If multiple non-equivalent candidates remain with differing generic signatures: `competing_hypotheses_unresolved`.
  - Certificate stores scope: evidence count, rule status, discovered hypothesis, latent vars, state/rule/relationship verification actions, adaptive depth, unresolved assumptions, uncertain actions.
- `CertifiedGate` fails closed on stale cert/hash and on uncertain actions. It does not blanket-refuse unless global reason set.

## Results

- **Historical budget500:** E/F: genuine21/27, strict100021, construction26/36, accuracy81.6%, coverage86.0%, silent hallucination 5.15%, false-SAFE1,595 (vs D1,599; A3,485, B1,968). All 3 ambiguous runs got uncertainty_reason and 3/3 regarded as uncertainty-flagged, but **zero-false-SAFE on ambiguous =0/3** (104 false-SAFE remain); coverage on ambiguous 65.3% unchanged from A/B/C/D.
- **Sealed budget500:** E/F coverage69.9%, accuracy63.2%, hall9.48%, false-SAFE2,115 (B2,006, A3,363); construction14/32 vs B17; ambiguity zero-false-SAFE0/2 (98 false-SAFE remain).
- **Fresh budget500 (qualification):** E/F hidden discovery12/26, strict100012, construction12/30, accuracy55.7%, coverage64.4%, hallucination13.55%, false-SAFE2,620 (B3,106; A4,460); ambiguous zero-false-SAFE0/2 (97 false-SAFE remain).
- **Ablation BU historical budget500:** gen21/s100015/construction26/36, accuracy83.3%, coverage86.5%, hall3.72% (best single-layer hallucination aside from hidden targets), false-SAFE1,148, CPU16.8s; better safety than BA but no strict1000 gain over B/fast-fit baseline.
- **Overall tradeoff:** E/F reduce false-SAFE substantially vs A/B on historical (1,595 vs3,485/1,968) but do so partly by abstaining/uncertainty flags and by improved rule/adaptive models; fresh coverage drops to64.4% (below85 target), accuracy55.7% (lower than B70.3 because abstentions count zero), hallucination still13.55% among emitted. Blanket refusal avoided (coverage not zero; historical86%), but uncertainty is not sufficient on ambiguous: per-action gating flags one action yet other learned rules still emit wrong accepted predictions (false-SAFE unchanged104/98/97). Need stronger stochasticity/identifiability detection and whole-model vs per-action calibrated policy; current uncertainty reasoning cannot distinguish missing latent vs stochastic reliably or estimate probabilities.

## Failure modes

- **Ambiguity:** deterministic templates don't represent stochastic; same-context conflict marks culprit action, but base model may have wrong rules for other actions; no probabilistic calibration; no whole-model UNKNOWN on ambiguity. Zero-false-SAFE handling remains0%.
- **Missing latent counters:** state verification recognizes need at405; uncertainty marks claim uncertain, coverage falls ~50%, but non-uncertain predictions still wrong (hall98% in cnt_bonus); more selective diagnosis/whole-model gate needed.
- **Competing hypotheses:** candidates mostly eliminated or behaviorally equivalent; unresolved competition check rarely triggers; equivalence-class certification not implemented explicitly.
- **Coverage target:** E/F coverage64–86% vs≥85 target; not met on fresh/sealed. Need adaptive per-action uncertainty or probabilistic calibration rather than coarse action gating.

## Positive

- On historical successful models, E/F achieve zero silent hallucination and 100% coverage for the latent-discovered subset; zero false-SAFE for those models (all false-SAFE concentrated in unresolved/ambiguous/control failures). The uncertainty framework prevents certified models from being silently wrong once accepted; residual error is in refusing/uncertainty calibration on failed ones.
- BU ablation shows certificate+uncertainty alone can cut hallucination from B-ish ~6% to3.7% and false-SAFE to1,148 on historical, without major accuracy loss (83.3 vs85.6), but coverage86.5% and strict1000 unchanged; a safety layer, not discovery.
