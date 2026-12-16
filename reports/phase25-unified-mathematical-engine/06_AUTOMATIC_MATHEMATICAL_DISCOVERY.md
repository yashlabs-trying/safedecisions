# Automatic Mathematical Discovery
## Spatial IR native discovery reproduction (Group 2)
Vendored actual Spatial IR discovery/eval code (commit b558f3f) was run over its 36 synthetic continuous ODE environments (not a substitute engine):
| Samples | Discovered within tol | Wrong supported | Silent wrong | Correct refusal | False refusal | Unexpected accurate |
|---:|---:|---:|---:|---:|---:|---:|
| 100 | 24/36 | 0 | 0 | 6 | 3 | 3 |
| 1000 | **27/36** | **0** | **0** | 6 | 0 | 3 |
- At budget 1000 all 27 expected-representable synthetic envs were discovered within 5% held-out tolerance (24 within tolerance +3 unexpected-but-accurate observational equivalents: delayed spring/thermal/omega²·sin proxy); 6 unsupported envs correctly refused; 0 wrong-supported/silent wrong/false refusal.
- Hidden-state module (`hidden_state.py`): state-conflict detectors flag latent-force and hidden-velocity; finite-difference state augmentation recovers hidden velocity; unknown mass parameter recovered (parameter estimation, not latent state); exponential latent-force mode detected but physical parameters wrong; actuator mode/temperature-friction not solved. This matches the Spatial IR report's NO GO for general hidden-state discovery.
- These are passive continuous trajectory samples (synthetic Level C), not matched to SafeDecisions' action budgets; the 27/27 and Phase24 results are not directly comparable.

## Phase25 Spatial IR difference-discovery bridge (Group 1 & 3)
We imported Spatial IR feature-library/STLSQ math identification into a discrete-time difference fitter over black-box observed transitions + action one-hot controls (`phase25/spatial_bridge.py`), exact-checking every observed transition before allowing a model.
- **Group 1 historical Phase24 100 envs:** B Spatial-only solved 5/100 construction/4 complete1000/11 spatial models, 0 hidden discoveries; D (baseline B + spatial fallback) kept hidden discovery 12/75 and strict1000 7/75, raised complete1000 22→24 (A), accuracy 63.86→64.62%, lowered hallucination 26.76→26.25% (false-SAFE 20,003→19,005) — modest gains, spatial used on 11 envs. Dual audit on 11 common envs: 5 both correct, 6 both wrong and agreeing; spatial-only had no hidden advantage.
- **Group 3 fresh sealed25 100 envs:** B standalone solved **15/25 observable affine mathematical-dynamic envs** with exact strict predictions (construction20/100 total, coverage21%, hall0.77%, timeouts10); D added spatial discovery to baseline: construction **23→37/100 (+14)**, complete1000 **14→28 (+14)**, accuracy **42.56→49.80% (+7.24pp)**, hallucination **39.46→29.48% (−9.98pp)** at comparable coverage (70.30→70.62%); all +14 gains are math-dynamic (1→15/25). Hidden discovery stayed 6/60. Timeouts remained 13/100 (10 math-affine timeouts occur in baseline construction/exploration before post-fit) and are failures.
- **Rule synthesis still matters:** on missing historical envs E hybrid+conditional synthesis gains conditional/coupled rules (4 coupled, 1 two-indep 80-step) but not strict1000; queue/FSM fail.
- **Conclusion:** Spatial IR mathematical discovery generalizes genuinely and dramatically to observable continuous/affine difference dynamics, but it does **not** automatically solve discrete hidden/guarded/FSM mechanisms; that remains representation+hypothesis/validation work.
