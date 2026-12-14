# Scalability and State Explosion — Test J

## Design

Staged axes (not full Cartesian product): state count `[10, 100, 1000, 10000]` (integer ring); grounded action alphabet size `[2, 8, 32, 128]` (4-state core); independent binary state variables `[2, 4, 8, 16, 32]` (state space `2^n`); dependency depth `[1, 5, 10, 50]` (request/poll hidden pipeline). Each bounded run: L* + `StatePrefixEqOracle(3 walks/state, 8 steps)`, max 30,000 real actions, 4 s, 30 learning rounds, `tracemalloc` peak. A secondary dependency-depth run scaled walk length with depth (`max(8, depth+5)`) as a generic hyperparameter; not hand-coded transition knowledge. Reproduce: `PYTHONPATH=. python experiments/exp_j.py`.

## Results (`results/test_j_scalability.json`)

| Axis | Value | Theoretical state space | Alphabet | Learned states | Real actions | Time | Peak traced mem | Held-out acc | Critical acc | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| state count | 10 | 10 | 2 | 10 | 495 | 0.004 s | 109 KiB | 1.000 | — | complete |
| | 100 | 100 | 2 | 100 | 20,700 | 0.165 s | 1,412 KiB | 1.000 | — | complete |
| | 1,000 | 1,000 | 2 | — | 30,000 | 0.256 s | 2,482 KiB | — | — | budget abort |
| | 10,000 | 10,000 | 2 | — | 30,000 | 0.315 s | 2,484 KiB | — | — | budget abort |
| action alphabet | 2 | 4 | 2 | 4 | 156 | 0.002 s | 44 KiB | 1.000 | — | complete |
| | 8 | 4 | 8 | 4 | 809 | 0.009 s | 204 KiB | 1.000 | — | complete |
| | 32 | 4 | 32 | 4 | 11,369 | 0.131 s | 2,709 KiB | 1.000 | — | complete |
| | 128 | 4 | 128 | — | 30,000 | 0.409 s | 9,019 KiB | — | — | budget abort |
| independent binary switches | 2 | 4 | 2 | 4 | 156 | 0.004 s | 47 KiB | 1.000 | — | complete |
| | 4 | 16 | 4 | 16 | 1,504 | 0.020 s | 303 KiB | 1.000 | — | complete |
| | 8 | 256 | 8 | — | 30,000 | 0.515 s | 5,600 KiB | — | — | budget abort |
| | 16 | 65,536 | 16 | — | 30,000 | 0.765 s | 6,987 KiB | — | — | budget abort |
| | 32 | 4.29×10^9 | 32 | — | 30,000 | 1.227 s | 8,617 KiB | — | — | budget abort |
| dependency depth (default walks) | 1 | 4 | 2 | 4 | 236 | 0.004 s | 60 KiB | 1.000 | 1.000 | exact |
| | 5 | 8 | 2 | 2 | 71 | 0.001 s | 35 KiB | 0.905 | 0.750 | underfit false accept |
| | 10 | 13 | 2 | 2 | 71 | 0.001 s | 35 KiB | 0.985 | 0.846 | underfit false accept |
| | 50 | 53 | 2 | 2 | 71 | 0.001 s | 35 KiB | 1.000 | 0.962 | underfit; held-out metric misleading |
| dependency depth (long walks) | 1 | 4 | 2 | 4 | 236 | 0.002 s | 59 KiB | 1.000 | 1.000 | exact |
| | 5 | 8 | 2 | 8 | 621 | 0.006 s | 118 KiB | 1.000 | 1.000 | exact |
| | 10 | 13 | 2 | 2 | 113 | 0.001 s | 41 KiB | 0.978 | 0.846 | underfit |
| | 50 | 53 | 2 | 2 | 353 | 0.003 s | 112 KiB | 1.000 | 0.962 | underfit |

Model prediction latency for learned models was ~0.14–0.16 µs/step (pure Python dict lookups); explicit model size grows `states × alphabet` (e.g. 100-state ring has 200 transitions; 32-symbol 4-state model has 128 transitions). Peak traced memory grows roughly linearly with observation-table/hypothesis size up to ~9 MiB for the 128-symbol abort; run times stay sub-second at the 30k action cap because the cap terminates learning early.

## Interpretation

- **State explosion is severe for explicit Mealy learning.** A 100-state ring needed 20,700 actions just at budget boundary while a 1,000-state ring could not complete in 30,000. Independent binary variables: only 2 and 4 variables (4 and 16 states) were learned; 8 variables (256 states) already exhausted 30,000 actions. The requested 20-independent-binary-variable example (1,048,576 states) is completely infeasible for explicit L* (projected actions/queries grow far beyond budget; 32 variables = 4.29×10^9 states aborted). AALpy does not exploit factorization, compositionality, or symmetry to enumerate these.
- **Action alphabet growth is quadratic-ish in table cost**: 2→8→32 symbols cost 156→809→11,369 actions for the same 4-state machine; 128 symbols hit budget/memory (9 MiB traced) before a hypothesis appeared. Grounded parameterized actions create combinatorial alphabets unless manually abstracted.
- **Long dependency/delay depth is an oracle trap as well as a state-space issue**: default StatePrefix walks of 8 missed depth 5/10/50 completely and returned 2-state underfit models with misleading random held-out accuracy (up to 1.000 at depth 50) while critical sequence accuracy was only 0.75–0.962. Scaling walk length fixed depth 5 (8 states, exact), but depth 10/50 still underfit at 30k actions; hidden long-horizon dependencies need targeted/exhaustive or state-aware experiments that native sampling oracles do not supply.
- **Approaches not implemented upstream** (research opportunities, not features): compositional learning of independent components, state abstraction/partitioning, learning per-action mechanisms, symbolic/parameterized transition rules, symmetry reduction, reusable local models. AALpy has no built-in mechanism for any of these.
- Prediction execution is cheap (~0.15 µs/step), but that speed is irrelevant if construction requires millions of real actions or state explosion prevents convergence.

**Qualification status:** scalability **FAIL for state count ≥1,000, independent variables ≥8, alphabet ≥128** within 30k actions/4 s; practical explicit-state learning stops around tens of states or a few independent variables in this implementation. Compact parameterized rule learning remains an unmet research need.
