# State Verification

## Implementation

`phase22/engine22.py`: `_state_verify_step`, `contrast_sequences`, `_update_same_context` override.

- Trigger: state layer enabled, contradiction exists (`first_contradiction_action`), need-state not yet recognized, latent not adopted, remaining budget >0.
- Probes: generic root-branch contrast histories up to length6 over ordered action pairs, e.g., `[a,a,a,a,b]`, `[a,a,a,b,b]`, `[a,a,b,b,b]`, `[a,b,b,b,b]`, `[a,a,b]`, `[a,b,b]`, `[a,b,a]`, `[a,a,a,b]`. Each executes real actions from root (resetting via snapshot) and adds evidence; same-observed-state/action different-outcome conflicts set `need_state_action`.
- Budget: capped at min(60, max(4, 15% total budget)); actions/experiments/conflicts counted (`state_verify_actions/experiments/conflicts`).

## Results

- Historical budget500 C–F: 177 / 108 state verification actions (C vs D/E/F because C runs more passes), conflicts observed on monotonic-counter cases.
- `p21_cnt_dev_bonus`: frozen B `need_state=None` (0/500); with state verification C/D/E crisply recognizes need-state only at action **405** (late because contrast queue reaches the right pattern near the end of the 20% reserved window); 1 conflict; hypothesis search then runs but no validated latent model (thresholded effect synthesis still failing). E/F mark unresolved hidden state and uncertainty-abstain; C/D emit unsupported visible predictions.
- On ambiguous stochastic `p21_amb_dev_randomgate`: need-state recognized at action3 (same action name marked uncertain); E/F still emit other actions and retain 104 false-SAFE total historical ambiguous budget500 — per-action gating did not eliminate wrong safe-action predictions.
- Ablation BS (state only) historical budget500: gen21/27, strict1000 15/27, construction26/36, accuracy81.5%, hall7.99%, false-SAFE2,142, CPU20.6s; essentially comparable to B (fast-fit ablation baseline) but did not improve strict1000; it does not discover monotonic counters by itself.

## Assessment

Layer 1 is implemented and can detect missing-state need that the frozen continuous DeBruijn path misses, but in the frozen implementation it is too late/expensive for monotonic counters and does not convert detection to a correct latent mechanism because observed effect synthesis/validation still fails. Its main realized benefit is feeding uncertainty/unresolved-hidden flags in E/F (abstention/refusal behavior), not additional construction. Need earlier targeted branching (explore multiple root histories online) and hysteresis for stochastic conflicts.

**Limitations:** no online symbolic detectability check beyond same-context conflict; no abstraction reasoning over monotonicity; no uncertainty estimate during state verification; does not consider hidden state under varying visible counts except via root branches; root-verification sequences generic, not minimized.
