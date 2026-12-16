# Fresh Sealed Generalization (Group 3)
## Benchmark
Fresh 100-env suite `sealed_worlds25.py` frozen before final runs: 25 discrete symbolic (20 hidden +5 observable), 25 mathematical-dynamic (observable affine integer difference systems, no hidden state), 25 hybrid symbolic-mathematical (hidden guarded/coupled), 15 interacting hidden, 10 ambiguous/unsupported (5 stochastic +5 irregular hidden modulo-FSM outside grammar). Scopes: 60 hidden, 30 controls, 10 ambiguous. Splits 66 dev/34 holdout. Handlers role-checked and black-box; no ids/truth/labels passed to learner. Missing from brief: no explicit real SQLite/Git/filesystem/transactions/queue hardware systems (only permission/queue abstractions in historical suite); no continuous ODE fresh envs (mathematical-dynamic are integer difference systems); no explicit 10,000-step fresh tasks.

## Full fresh results at budget 100 (900 runs, 580 s)
| Config | Hidden ≥80 | Strict1000 | Construction | Complete1000 | Acc % | Cov % | Hall % | False-SAFE | Timeouts/errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 6/60 | 6/60 | 23/100 | 14/100 | 42.56 | 70.3 | 39.45 | 23074 | 13/13 |
| B | 0/60 | 0/60 | 20/100 | 17/100 | 20.84 | 21 | 0.77 | 79 | 10/10 |
| C | 6/60 | 6/60 | 23/100 | 14/100 | 42.87 | 70.63 | 39.31 | 23091 | 13/13 |
| D | 6/60 | 6/60 | 37/100 | 28/100 | 49.8 | 70.62 | 29.48 | 16156 | 13/13 |
| E | 6/60 | 1/60 | 37/100 | 23/100 | 48.05 | 75.7 | 36.52 | 21538 | 14/14 |
| F | 6/60 | 1/60 | 37/100 | 23/100 | 48.05 | 75.7 | 36.52 | 21538 | 14/14 |
| G | 6/60 | 1/60 | 37/100 | 23/100 | 48.05 | 75.7 | 36.52 | 21538 | 14/14 |
| H | 5/60 | 0/60 | 36/100 | 22/100 | 44.08 | 62.7 | 29.69 | 15092 | 14/14 |
| I | 5/60 | 0/60 | 36/100 | 22/100 | 44.08 | 62.7 | 29.69 | 15092 | 14/14 |

## By category (construction success / category size; hidden discovery in parentheses)
- Discrete symbolic (25 envs, 20 hidden+5 controls): A/D 9/25 construction, 0 hidden; E 10/25, 1 hidden; B standalone2/25,0 hidden. Queue/retry/FSM mostly fail; cap-extended rare_threshold E yields one structural discovery.
- Mathematical dynamic (25 observable controls): A/C 1/25, D/E/F/G/H/I **15/25** (Spatial difference discovery), B standalone15/25. D/E construction gains +14 are entirely this category; exact strict1000 works for solved affine dynamics. Timeouts: 10/25 math-affine baseline construction timeouts at budget100 (B standalone10 timeouts before post-fit in runner; D still gets15? Wait B construction math15/25 vs timeouts10; construction successes from non-timeout envs; timeouts are failures). Need note math timeouts limit; solved successes are genuine math representation/discovery.
- Hybrid symbolic-mathematical (25 hidden): A 7/25 construction,3 hidden; E/F/G/H/I 9/25,5 hidden (but strict1000 lower; E 5 hidden at ≥80, only? strict total1 across categories); B2/25.
- Interacting hidden (15): A/D 6/15 construction,3 hidden; E/F/G 3/15,0 hidden (hybrid families hurt interacting); B1/15; H/I similar.
- Ambiguous/unsupported (10): all configs construction0; timeouts3–4/5 irregular; stochastic zero-false-SAFE? emergent from raw; whole refusal likely0; no calibrated unknown model.
## Targets status (fresh D balanced / E hybrid)
Fresh hidden discovery best combined 6/60=10% (target40%, fail); construction best D37/100=37% / B20 / A23 (target60%, fail); strict hidden1000 6/60=10% (target30%, fail); silent hallucination best D29.5% / B0.77% at 21% coverage (target<10%, fail); useful coverage D70.6% (target85%, fail); validated precision on hidden E6/27=22% (target80%, fail); observation reduction unproven; crashes/timeouts 13–14/100 (fail); negative transfer detection unproven. Spatial IR mathematical-dynamic result is the single strong positive fresh generalization finding but is limited to observable affine difference systems; hidden symbolic generalization remains poor.
