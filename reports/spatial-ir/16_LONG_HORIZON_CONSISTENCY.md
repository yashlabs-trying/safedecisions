# Long-Horizon Consistency and Validation

## Monitor implementation (`consistency.rs`)
`monitor_core_trajectory` checks each frame for non-finite values/time, time monotonicity, state bounds (`impossible_state`), event ordering/time containment, energy balance (`E_{i+1}−E_i` vs trapezoidal `∫(external_power−dissipation)dt` using declared invariant expressions), isolated momentum conservation, custom invariants, joint-distance and custom constraints, relationships at geometric positions, non-penetration helper (bounding-sphere), and validation-scope extrapolation (horizon, parameter ranges). Violations classify origin `numerational_candidate`/`model_or_numerical`/`model_candidate`/`representational`; energy/momentum residuals and max/relative metrics recorded. Invariants require explicit assumptions (dissipation, external power, isolated) — no blanket conservation claims.

## Long-horizon open-loop qualification (`raw/long_horizon_results.json`)
Decision steps evaluated: 1, 10, 40, 80, 100, 250, 1000, 10,000; decision dt=0.05 s; physics dt=0.01 s; 5 internal substeps per decision; action frequency 0 Hz (open loop, no resync, no oracle). Physical duration 500 s; 10,000 decision steps = 50,000 internal integration steps.

| Scenario | Type | Source status | 10,000-step completion | First divergence | Useful coverage | Silent incorrect | Final rel error |
|---|---|---|---|---:|---:|---:|---:|
| exact free fall | exact supplied | valid | yes | none | 1.0 | 0 | ~0 |
| exact damped oscillator | exact supplied | valid | yes | none | 1.0 | 0 | ~0 |
| exact harmonic oscillator | exact supplied | valid | yes | none | 1.0 | 0 | ~0 |
| exact resource transfer | exact supplied | valid | yes | none | 1.0 | 0 | ~0 |
| learned damped oscillator (k=7,c=0.4) | learned | SUPPORTED | yes | none | 1.0 | 0 | 4.1e-13 |
| learned nonlinear pendulum | learned | SUPPORTED | yes | none | 1.0 | 0 | 2.4e-13 |
| learned coupled resource transfer | learned | SUPPORTED | yes | none | 1.0 | 0 | 1.1e-14 |
| delayed spring approximate | partially identified/delayed | SUPPORTED (falsely accepted at 5 s) | no | step 6 (0.30 s) | 0.0006 | 9995 | 7.8e125 (unstable extrapolation) |
| hidden latent force | hidden state | UNKNOWN (correct refusal) | no emitted prediction | n/a (forced observable-only model diverges) | 0.0 | 0 trusted / forced model wrong | n/a |
| parameter change k7→k9 at t=10 s | parameter-changing | SUPPORTED on k=7 | mixed: fails at 250 steps, passes later after decay | step 213 (10.65 s) | 0.9805 | 195 | 5.8e-44 |

The delayed-spring SUPPORTED status came from validation on 5 s trajectories where delay effect was small; longer-horizon evaluation exposed model error. Parameter-change case shows error returns below tolerance after transient decay at later horizons (250-step checkpoint fails, 1000/10000 pass) — open-loop error is not monotone; report both.

## Hallucination/consistency stress test (`raw/hallucination_stress_results.json`)
15 defect cases; validation/dimensional/geometric/physical admissibility/stale certificate detected 4; consistency invariants/extrapolation 3; simulation refusal of unknown state 1 → **8/15 internally detected**. Independent observation/reference detected 10 cases. **7 physically wrong but internally consistent** cases: consistent wrong mass, wrong initial velocity, accounted hidden external force, wrong friction coefficient, missing object with no relationship, wrong collision geometry, incorrect learned coefficient in world without invariant. Wrong stiffness with stale energy invariant, missing force without external power, corrupted parameter outside declared range, invalid units, negative mass, missing referenced object and stale certificate were detected. Explicit conclusion: internal consistency cannot certify agreement with reality; wrong gravity/mass/friction or corrupted learned coefficient can satisfy all internal mathematics.
