# cvc5 Rule Synthesis Results on V2 Failure Families

Budget: 300 ms per SyGuS function, up to 2 CEGIS rounds, all action labels for each environment. "Resolved" means synthesized state+acceptance rules exactly match an independent held-out 80-step random trajectory; this is stricter than per-function synthesis.

| Failure family | Phase17 baseline | cvc5 variant | Resolved | Mean held-out accuracy | Mean time | Timeouts | Unsat functions |
|---|---:|---|---:|---:|---:|---:|---:|
| mod_advance (5) | 0/5 | base no modulo | 0/5 | 37.0% | 1.62s/env | 0 | 25 |
| | | expanded no CEGIS | 1/5 | 97.75% | 0.38s/env | 0 | 0 |
| | | expanded+CEGIS | 1/5 | 97.75% | 0.47s/env | 0 | 0 |
| coupled_counters (4) | 0/4 | base no modulo | 0/4 | 85.94% | 0.52s | 0 | 4 |
| | | expanded no CEGIS | 0/4 | 84.06% | 0.55s | 0 | 4 |
| | | expanded+CEGIS | 0/4 | 84.06% | 1.43s | 0 | 12 |
| entity_permissions (5) | 0/5 | base no modulo | 1/5 | 96.5% | 0.60s | 0 | 4 |
| | | expanded no CEGIS | 1/5 | 96.0% | 0.67s | 0 | 4 |
| | | expanded+CEGIS | 1/5 | 95.25% | 2.21s | 0 | 20 |
| sqlite_unique (5) | 0/5 | base no modulo | 0/5 | 83.5% | 0.14s | 0 | 0 |
| | | expanded no CEGIS | 0/5 | 83.5% | 0.14s | 0 | 0 |
| | | expanded+CEGIS | 0/5 | 84.5% | 1.07s | 0 | 1 |

Key findings:
- Adding modulo/division to the generic grammar raised modular arithmetic held-out accuracy from 37% to 97.75%; one environment fully resolved at the 80-step state+acceptance criterion. The other four reached ~98% but failed rare swap/equality preconditions.
- Grammar expansion did **not** resolve coupled-counter, SQLite UNIQUE, or multi-entity permission environments. cvc5 frequently returned unsat for some functions where the transition relation required structure outside the bounded depth-2 template (or needed better counterexample/entity parameterization).
- CEGIS added counterexamples (21–215 per family) and time, but did not improve resolved counts in this bounded experiment; it slightly reduced entity accuracy due inconsistent refinement/grammar fit.
- Total solver wall across all 60 env-variant runs: 46.5s; no solver timeouts at this per-function budget. "Resolved" counts are 0/5 SQLite, 0/4 coupled, 1/5 mod, 1/5 permissions; total 3/19 failure environments under this synthesis-only pipeline.

This is a real, partially successful mathematical synthesis result, not a solved world-construction system.
