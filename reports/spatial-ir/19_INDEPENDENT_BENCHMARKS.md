# Independent Benchmarks and Qualification

## Evidence levels
- **Level A (analytic):** 14 core scenarios (free fall RK4/symplectic/Verlet, projectile, uniform acceleration, constant velocity, circular motion, harmonic spring, underdamped/overdamped oscillators, small-angle pendulum, Newton cooling, event bounce, controlled oscillator, spring+gravity) plus analytic checks in Rapier (free fall, projectile, bounce apex, elastic/inelastic/partial collisions) and 27 representation/geometric checks.
- **Level B (independent simulation):** SciPy DOP853 references for nonlinear pendulum, coupled oscillators, quadratic drag, two-body heat, resource transfer, controlled oscillator; MuJoCo 4.1.0 references for pendulum period and friction stopping distance; Rapier vs analytic contact/joint/force cases.
- **Level C (observationally learned, clearly synthetic):** 36 sealed environments, budgets 10–1000; all observations synthetic Gaussian/noiseless generated with `solve_ivp` (delayed envs fine-step Euler history).

## 68-scenario deterministic reference suite (`raw/physics_bench_results.json`, worlds in `spatial-ir/benchmark/worlds/`)
| Family / backend | Scenarios | Passed | Representative metrics |
|---|---:|---:|---|
| Core analytic/level A | 14 | 14 | RK4 freefall pos rel err 1.3e-14, vel 1.8e-15; symplectic pos 3.7e-3; damped x 2.1e-10 (v reference derived by gradient 1e-2); event timing 4.4e-16, post-bounce velocity 4.5e-4 relative; others <1e-8 |
| Core SciPy reference | 6 | 6 | nonlinear pendulum theta 2.7e-9, omega 3.6e-9; coupled oscillator max 2.7e-9; controlled oscillator x 8.3e-12; drag/heat/resource within 1e-2 predeclared tolerance |
| Rapier rigid-body/contact | 19 | 19 | bounce apex rel err 3.1e-3; elastic velocity exact; friction distance rel err 4.1e-4; incline 2.0e-4; stack height max err 1.53e-3 m, penetration 0; pendulum period 2.0e-3 rel; articulated center err 1.8e-2; prismatic 5.4e-4; drag/spring mechanisms < tolerance; impulse/force actions exact; fixed joint residual within 2 cm |
| Representation/spatial/units | 27 | 27 | see `04`/`05`; all dimensional/geometric/relationship/certificate checks passed |
| Cross-engine Rapier vs MuJoCo | 2 | 2 | pendulum period rel diff 2.3e-6; friction stopping distance rel diff 9.3e-4 |
| **Total** | **68** | **68** | suite wall time 0.53 s |

Predeclared scale-aware tolerances (in script before run; not lowered): analytic ODE pos 5e-3, vel 1e-2, SciPy 1e-2, Rapier free fall 2%, collisions 8%, friction/incline 15%, joint period 15%, articulated 8%, force mechanism 5%, stacking 3 cm, penetration 1 cm, MuJoCo comparisons 15–25%. Note exact equality was never the universal criterion; tolerances are per family and some are generous (e.g., articulated motor factor 1000 tuning, collision 8%).
The internal monitor counted one tiny damped energy-tolerance violation (numerical candidate) out of 4 exact long-horizon worlds; failures were not hidden — see `17` and raw traces.

## 36-environment discovery benchmark
Detailed in `08_AUTOMATIC_EQUATION_DISCOVERY.md`; headline at budget 1000: 27/27 representable solved, held-out 13/13, 6 correct refusals, 3 unexpected accurate within tolerance, 0 false refusals/silent wrong models; mean discovery 0.026 s/env; total 29,055 observation samples across 145 independent trajectories for 36 envs at B=1000. Low budgets (10/25/50) mostly fail/refuse, which we report rather than hiding.

## Long-horizon, stress, branching, performance, agent benchmarks
See `16`, `17`, `20`, `18`. All raw JSON traces preserved under `raw/` and selected evidence in `evidence/`/`traces/`.

## Honest qualification notes
- All discovery datasets/trajectories are synthetic; none of these results are real-world physical validation.
- MuJoCo agreement validates cross-engine consistency of specific models, not reality.
- Some Level A “analytic” comparisons for damped/nonlinear cases use independent SciPy reference at tight tolerance; labelled B where applicable.
- Frozen discovery manifest created before sealed run; final implementation hash manifest created after qualification runs (disclosed). No threshold was lowered after seeing results; where tolerance/threshold choices affect interpretation they are stated in raw tolerances.
