# Failure Atlas

## A. Discovery and modeling failures
1. **Low-data collapse (10–50 samples):** 0–1/36 success, 25–26 false refusals; causes insufficient trajectory samples/derivative noise/resolution. Fix: more independent experiments (B≥100 here), weak-form derivative estimation, not lowering refusal thresholds.
2. **Hidden latent state:** hidden latent force (mode detected, parameters wrong: c_z 0.18 vs 1.5, decay +1.15 vs −0.3), actuator mode not identified, temperature-friction near-observational-equivalence; hidden unobserved velocity only solved by derivative augmentation; main discovery returns UNKNOWN (correct refusal, 0 coverage). Root cause: missing predictive state representation and latent identifiability.
3. **Delayed systems / time-scheduled effects:** delay-spring and delay-thermal were falsely accepted within 5 s (unexpected accurate; delay effect small), delay-spring diverged at step 6 over longer horizon; scheduled force refused. Root cause: state representation lacks history/time event; validation horizon too short.
4. **Outside-library / conditional mechanisms:** omega²·sin(theta) at some budgets yielded proxy model unexpected accurate; conditional relay feedback produced silent wrong model at B=250 (error 2.70) before refusals at higher budgets; expansion candidates limited pool; no mechanism for general conditionals in feature library.
5. **Noisy measurements:** false refusals up to B=250; noisy damped wrong-supported at B=500 (12.2% error) before correct discovery at B=1000 (0.77%). Root cause: noise/validation floor and finite data; fix more data/weak formulation not relaxed criteria after freeze.
6. **Observational equivalence:** outside_exp_damping at B=250 used `0.19*omega` instead of `omega*exp(-theta²)` within tolerance; cannot claim true structure recovery.
7. **Collinearity/identifiability:** pendulum theta vs sin(theta) initially produced spurious combinations; backward pruning fixed most; still unidentifiable weak effects.

## B. Physics/backend failures and bugs fixed during qualification
- Rapier 0.36 deferred effective mass update until first step → impulse from rest produced Δv=0; fixed by recomputing mass properties at compile. This is a documented backend integration trap.
- Motor `factor=1` caused large velocity tracking lag; factor 1000 gave kinematic agreement (documented tuning).
- Rapier default friction/restitution combine + ground=0 caused bounce apex ~0; matched coefficients fixed; explicit ownership/unknown refusal remains.
- Event parameter `e` was shadowed by Euler constant in expression parser → bounce post-velocity wrong (26.9 instead of 7.9 m/s); removed reserved `e` (use `exp(1)` for Euler); event timing now exact.
- Angle dimension as separate base dimension broke energy expressions; adopted SI convention rad dimensionless with explicit unit scale conversions (documented).
- Literal `0`/`300` without units rejected by dimension checker in scenarios; required `const(..., "unit")`/parameters; strictness intentional.
- Rapier f32 and solver/contact approximations; tolerances predeclared per family; no cross-platform bitwise claim.

## C. Validation and consistency failures
- **7/15 physically wrong but internally consistent defects undetected:** consistent wrong mass, wrong initial velocity, accounted hidden external force, wrong friction coefficient, missing object without relationship, wrong collision geometry, wrong learned coefficient in world without invariant. Also any wrong gravity/mass/friction with matched invariant remains internally consistent; only independent observations detect.
- Monitor energy tolerance too tight misclassified RK4 numerical residual (~2.7e-7) as violation in stress base; numerical vs model classification requires numerical scale / timestep convergence evidence; fixed test tolerance/kept category diagnostic.
- Validation split from limited trajectories can miss extrapolation (delayed model accepted at 5 s; angle-sin wrong proxy on limited coverage earlier debug); independent held-out/longer-horizon tests needed.
- Certificate circularity risk from hashing certificate inside fingerprint was found and fixed (fingerprint excludes certificate itself; stale version/content detected; memory promotion requires evidence).
- Rapier constraint monitor does not provide full energy/momentum invariant checking (only spatial/relationship/contact constraints in current prototype); no nonpenetration invariant for core force-only scenes.

## D. Agent / RL failures and caveats
- Partial-observation agent experiment succeeded because tasks are easy and finite-diff velocity accurate; hidden-state/partial-observability robustness not demonstrated; privileged-state baseline reported separately, not counted as deployable improvement.
- Error/termination expressions can require unit-bearing constants (strict dimension checker); no hidden ground truth passed to observe; false completions 0 in tested episodes due independent verification admission, but admission is in benchmark harness not a general RL data pipeline.
- No real-world RL or photographic perception; synthetic only.

## E. Integration/limitations
- Native Scenic not executed (dependency weight); OpenModelica not installed/executed; MuJoCo only hand-built equivalent reference models; Rapier backend rejects ODE/event/algebraic mechanisms; core has no rigid rotations/contacts; FMI isolation not implemented; cross-engine comparisons are evidence, not truth.
