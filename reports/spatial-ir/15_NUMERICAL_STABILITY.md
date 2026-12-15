# Numerical Stability and Recovery

## Numerical methods implemented/evaluated
- **RK4** (fixed-step, core default): high accuracy explicit; tested 20/20 core scenarios; event bisection adds sub-step accuracy without changing integrator ownership.
- **Semi-implicit (symplectic) Euler** for detected scalar position/velocity pairs and core particle forces: free-fall symplectic test passed within 0.5% position tolerance; energy invariant monitored.
- **Velocity Verlet**: free-fall test passed; supports velocity-dependent forces via predictor acceleration evaluation.
- **Backend integration**: Rapier impulse solver with substeps (`backend.substeps`, bounded `dt > 1s` rejected); MuJoCo reference uses explicit RK4/C semi-implicit internals, not unified.
- **Events**: guard margins recursively computed for comparisons/`&&`/`||`/`!`; rising-edge detection; 48 bisection iterations; post-effect continuation; bounded 32 event iterations per substep; exact event timing verified against analytic bounce (relative timing error ~4e-16).
- **Substepping**: CLI/core `step(dt)` divides dt by `backend.substeps`; decision steps in long-horizon tests use dt=0.05 s with 5 internal substeps at 0.01 s (reported explicitly). `dt > 1.0 s` rejected; `max_steps` cap enforced; `semi_implicit`/`verlet` reject unpaired scalar variables.
- **Timestep convergence**: helper `timestep_convergence_error` runs dt vs dt/2 and reports max state differences (not wired into all benchmarks; monitor tracks local integration residuals instead).

## Stability findings
- Exact core worlds 4/4 completed 10,000 decision steps (500 s) open-loop (freefall, damped, undamped harmonic, resource transfer); monitor violations: 1 tiny damped energy tolerance event (numerical candidate); details in `raw/long_horizon_results.json`.
- Learned worlds 3/3 completed 10,000 decision steps (errors ~1e-13–4e-13 relative); learned nonlinear pendulum remained stable due correct sin/linear damping discovery.
- Delayed-spring approximate model was numerically stable but physically wrong → diverged to ~7.8e125 error; monitor must not confuse model error with instability. Hidden-state model refused.
- Hallucination stress observed numerical energy residual ~2.7e-7 vs tight tolerance 1.2e-7 in one baseline; classified `numerical_candidate`; diagnostics should expose numerical scale separately (config field exists). With realistic 1e-4 tolerance true model defects produced large residuals; monitor still cannot detect self-consistent wrong models (e.g. wrong mass/gravity).
- No stiff-system implicit solver, DAE/DAE-index handling, or adaptive step-size in core; explicit methods can be unstable for stiff mechanisms. Rayon/parallelism not used. Core has no rotational dynamics/contact; Rapier f32 dynamics can differ between builds/platforms (only same-build byte-exact replay tested).

## Recovery procedures defined
1. Record first invalid transition/time/state diagnostics in monitor report.
2. Preserve diagnostic evidence (`violations`, frame index, residuals, extrapolation warnings).
3. Restore verified snapshot (`AgentEnv::restore`, `RapierBackend::restore_bytes`) after checking world revision fingerprint; reject stale revision snapshots.
4. Classify numerical vs model error using numerical_scale/convergence evidence; reduce dt/revise mechanism or return UNKNOWN.
5. Never admit contaminated trajectory to trusted data; `MemoryStore` records counterexamples/challenged status; reality-assisted corrections have explicit field in `WorldStateRecord` (not currently wired to an external reality oracle).
