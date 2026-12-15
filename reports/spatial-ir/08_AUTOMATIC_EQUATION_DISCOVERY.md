# Automatic Equation Discovery

## Pipeline implemented (`spatial-ir/python/spatial_ir_lab/discovery.py`)
Observations (`t, X, U`, multiple independent trajectories) → state/control representation & dimensional metadata → candidate feature library → derivative estimation (finite difference with optional Savitzky–Golay, or weak/integral form with compact test function φ(s)=(1-s²)³, LHS=−∫x_target dφ/dt, RHS=∫θ(x,u)φ) → grouped parameter fitting → sparse regression (STLSQ with column scaling + ridge + relative thresholds) → **backward support pruning** with validation NRMSE + per-term complexity penalty → competing sparse supports → validation-trajectory residual check → bounded hypothesis-space expansion → executable Spatial IR mechanism JSON. No LLM, no target-specific features, no ground-truth visibility inside discovery functions.

## Documented library priors (`FEATURE_LIBRARY_PRIORS`)
- `poly`: constant, linear state/control, all quadratic monomials.
- `poly_trig`: + sin/cos only for angle-like/dimensionless variables.
- `extended`: + `x*|x|` (quadratic drag), `1/(1+x²)`, generic radial rational basis `1/r^k`, `x_i/r^k` (k=1,2,3) over length-dimensioned variables (`r=sqrt(sum x_length²)`).
- `expanded` (generic composition pool, bounded): products/compositions `x_i*sin(x_j)`, sin·cos, `x_i*|x_j|`, `x_i*exp(-x_j²)`, `x_i/(1+x_j²)`, `sin(x_i)/(1+x_j²)`, `x^3`, etc., selected by validation-residual error reduction (up to 6 candidates per round, max 2 rounds). No benchmark-specific formulas are inserted.
Ground-truth equations are only in `worlds.py` used by the evaluator; discovery receives trajectories + state/control names/units/dims.

## 36 synthetic environments
Categories: familiar new parameters (4), unfamiliar combinations (4), nonlinear (4), hidden state (5), controlled motion (4), coupled systems (4), noisy measurements (4), delayed effects (3), outside initial library (4). Split: 18 dev / 18 fresh held-out (normalized index split, 50% held-out). Data budgets: 10, 25, 50, 100, 250, 500, 1000 samples; actual mappings also record independent trajectories and samples/trajectory (e.g. budget 1000 → 4–6 trajectories, ~29,055 samples total across 36 envs; 145 independent trajectories). Sealed pre-run freeze: `raw/discovery_freeze_manifest.json`; hashes of discovery/worlds/eval/runner matched current files at audit time.

## Results (synthetic Level C only; `raw/discovery_results.json`, `discovery_summary.json`)
Overall across 7 budgets (252 runs): 99/252 discovered within tolerance, 5 wrong-supported, 1 silent-wrong, 85 false refusals, 50 correct refusals, 12 unexpected-accurate models; median held-out relative error 0.001; mean discovery time 0.019 s/run.

| Budget samples | Env success (/36) | Wrong/silent | False refusal | Correct refusal | Unexpected accurate | Held-out success |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 0 | 1/0 | 26 | 9 | 0 | 0 |
| 25 | 0 | 1/0 | 26 | 9 | 0 | 0 |
| 50 | 1 | 1/0 | 25 | 9 | 0 | 1 |
| 100 | 24 | 0/0 | 3 | 6 | 3 | 10 |
| 250 | 23 | 0/1 | 4 | 5 | 3 | 10 |
| 500 | 24 | 2/0 | 1 | 6 | 3 | 11 |
| 1000 | **27** | **0/0** | **0** | 6 | 3 | **13** |

At budget 1000 the 27 representable environments (11 parameter_fit, 2 parameter_fit_with_control, 14 of 16 structure_discovery) all succeeded; held-out split representable 13/13 succeeded; 9 expected-unsupported environments yielded 6 correct refusals + 3 “unexpected accurate” models within 5% (delayed spring, delayed thermal, omega²·sin proxy discovered via expansion) — these are observational-equivalence successes, not proof of true structure. Structure discovery vs parameter fitting distinction: parameter fits are 11/11 + 2/2; structure tasks include nonlinear/exogenous/coupled/controlled families. Notable failures remain at low budgets (noise false refusals up to B=250; small-sample derivative/weak-quadrature), conditional-feedback silent wrong at B=250 (fixed by refusal at 500/1000), and hidden-state envs refused (correctly) by fully-observed model.

Failure reasons are auto-diagnosed: hidden variable conflicts, inadequate features outside expanded library, noise-limited, optimization/feature failure, state representation. We do not claim causal discovery: sparse regression can find predictive equations that approximate within the tested domain without identifying true mechanism (e.g., omega²·sin omitted at some budgets).

## PySINDy native comparison and parameter-fit baseline
- Native PySINDy 2.1.0 (`PolynomialLibrary(degree=2)`, `STLSQ(0.05)`, FiniteDifference) on 8 polynomial environments: 8/8 SUPPORTED with held-out derivative NRMSE 0.0007–0.0075; our pipeline also 8/8. PySINDy was not used for our weak-form/expansion/hidden-state pipeline (optional offline reference only).
- Supplied-true-structure parameter-fit baseline (evaluator supplies exact terms, fit coefficients via weak least squares): validation NRMSE ~0 for all 7 tested polynomial envs; this measures easier parameter estimation, not equation discovery.
- Expansion ablation: enabling bounded expansion changed 4/5 tested expansion envs from false refusal to discovered-within-tolerance (cubic spring, spring+quadratic drag, theta·sin(theta), omega·exp(-theta²)); `nonlin_quad_drag` already representable in extended. Cost measured per-env in `raw/ablation_extras_results.json`.
- Hypothesis-space expansion only triggers when validation NRMSE > floor (0.01 noise-free; max(0.05, 2*noise_std) noisy), and candidate selection compares actual validation error reduction on training refit; bounded (max 2 rounds, 6 candidates/round).
