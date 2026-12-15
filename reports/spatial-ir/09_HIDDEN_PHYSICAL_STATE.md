# Hidden Physical State

## Capability separation
Parameter estimation (unknown constants with a known structure) is kept separate from latent-state discovery (unobserved state variables with their own dynamics). Phase 21 files were inspected read-only; no report existed, and our module is independent (`hidden_state.py`, `raw/hidden_state_results.json`).

## Missing-state recognition
Observed-state conflict test buckets near-identical observations (rounded 0.01 with controls included) and measures derivative spread / RMS derivative:
| Environment | Conflict ratio | Conflicting buckets | Interpretation |
|---|---:|---:|---|
| hidden_latent_force_state | 1.036 | 4 | strong missing-state signal |
| hidden_unobserved_velocity | 1.999 | 144 | strong missing-state signal (velocity absent) |
| hidden_actuator_mode | 0.0 | 0 | not detected by bucket test (time-scheduled switch); discovery still refuses due residual |
| hidden_temp_friction | 0.0004 | 115 | effect too weak/noise-limited to distinguish from observable dynamics |
| hidden_mass_parameter | 0.015 | 124 | correctly low (controlled observable differences; not missing state) |

## Candidate latent-state fitting (`fit_linear_latent_force`)
Observed linear acceleration model + one exponentially decaying latent state `z' = a z` with shared coupling `c_z` and per-trajectory `z0`, fitted by nonlinear least squares on weak-form windows:
- `hidden_latent_force_state`: validation residual improved **55.7%** (base NRMSE 0.486 → 0.190-ish absolute RMSE ratio), so a latent mode is detected. **Recovered physical parameters were wrong** (`c_z=0.183` vs true 1.5; `decay_a=+1.152` vs true −0.3) because latent scale/sign/decay are not identifiable from short finite-horizon data without normalization or active perturbation. Status: `latent_mode_detected_parameters_uncertain`; not claimed as solved.
- `hidden_actuator_mode`: not identified (improvement −12.6%); step change at t=2 s not representable by one exponential latent.
- `hidden_temp_friction`: tiny base residual (observed model relative RMSE ~0.043) gives 91.8% relative reduction with a latent fit, but effect is near observational equivalence; status not claimed as robust identification.

## Hidden velocity recovered by state augmentation
For position-only observation of a damped oscillator, finite-difference velocity augmentation (`v≈dx/dt` from Savitzky–Golay) followed by weak-form discovery recovered `x' = 1.0000086 v`, `v' = -4.99989 x - 0.149999 v` (held-out position max relative error **1.37%**, threshold 5%). Status: recovered by state augmentation. This is a hidden state made observable by derivative augmentation, not automatic latent-dynamics induction.

## Parameter estimation case (not latent state)
`hidden_mass_parameter` with known applied force: regression recovered mass 3.200012 kg vs true 3.2 kg (relative error **3.8e-6**), status parameter_identified.

## Active experiment selection and ambiguity
Two candidate explanations (mass 3.2 with no bias vs mass 1 with additive bias) both match a single constant-force experiment; varying force/initial velocity separates predictions. Deterministic search over candidate experiments chooses F=8 N, initial v=−2 m/s with predicted acceleration divergence 9.4 m/s². This demonstrates data-efficient active discrimination; it has not been run closed-loop on a real robotic/experimental apparatus.

## Failures and limitations
Fails on discrete/switch latent modes, delayed hidden buffers, and nonlinear latent couplings; parameter non-identifiability and model-choice ambiguity remain; active experiments are simulated selection only; no real observations. Highest-impact missing capability identified: principled inference of minimal latent predictive state + identifiability-aware refusal (see `23_MISSING_RESEARCH_AREAS.md`).
