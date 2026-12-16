# Observation Efficiency
## Matched-budget setup
Observation budgets were matched in actions for Group1/Group3 main comparisons (budget100 both). Staged Phase25 observation efficiency used a 10-env stratified subset (2 per fresh category; hidden5, controls math2, ambiguous2? see IDs in raw) across budgets 10/25/50/100/250/500/1000 for configs A,B,D,E,G (350 runs, 136.5 s, timeout1.5s). Spatial IR historical reproduction uses passive sample budgets 100/1000 and is reported separately; it is **not** compared as if equal to SafeDecisions action budgets.

## Staged budget curve (10-env subset; counts shown / denominator)
| Budget | Config | Hidden ≥80 | Construction | Acc % | Cov % | Hall % | Timeouts |
|---:|---|---:|---:|---:|---:|---:|---:|
| 10 | A | 0/6 | 1/10 | 26.5 | 90.2 | 70.6 | 0 |
| 10 | B | 0/6 | 0/10 | 6.4 | 20 | 67.9 | 0 |
| 10 | D | 0/6 | 1/10 | 32.5 | 90.2 | 63.9 | 0 |
| 10 | E | 0/6 | 1/10 | 32.5 | 90.2 | 63.9 | 0 |
| 10 | G | 0/6 | 1/10 | 32.5 | 90.2 | 63.9 | 0 |
| 25 | A | 0/6 | 1/10 | 39.4 | 83.7 | 52.9 | 0 |
| 25 | B | 0/6 | 3/10 | 49.7 | 60 | 17.1 | 0 |
| 25 | D | 0/6 | 3/10 | 58.2 | 83.7 | 30.4 | 0 |
| 25 | E | 0/6 | 3/10 | 58.2 | 83.7 | 30.4 | 0 |
| 25 | G | 0/6 | 3/10 | 58.2 | 83.7 | 30.4 | 0 |
| 50 | A | 0/6 | 1/10 | 45.2 | 80.2 | 43.6 | 1 |
| 50 | B | 0/6 | 3/10 | 49.4 | 50 | 1.3 | 0 |
| 50 | D | 0/6 | 3/10 | 58.8 | 80.2 | 26.7 | 1 |
| 50 | E | 0/6 | 3/10 | 58.8 | 80.2 | 26.7 | 1 |
| 50 | G | 0/6 | 3/10 | 58.8 | 80.2 | 26.7 | 1 |
| 100 | A | 0/6 | 1/10 | 43.3 | 70.4 | 38.5 | 1 |
| 100 | B | 0/6 | 3/10 | 29.9 | 30 | 0.3 | 0 |
| 100 | D | 0/6 | 3/10 | 48.3 | 70.4 | 31.4 | 1 |
| 100 | E | 1/6 | 4/10 | 58.1 | 77 | 24.5 | 1 |
| 100 | G | 1/6 | 4/10 | 58.1 | 77 | 24.5 | 1 |
| 250 | A | 1/6 | 1/10 | 35.5 | 51.3 | 30.9 | 2 |
| 250 | B | 0/6 | 0/10 | 0 | 0 | NA | 2 |
| 250 | D | 1/6 | 1/10 | 35.5 | 51.3 | 30.9 | 2 |
| 250 | E | 2/6 | 2/10 | 39.7 | 60.9 | 34.8 | 3 |
| 250 | G | 2/6 | 2/10 | 39.7 | 60.9 | 34.8 | 3 |
| 500 | A | 1/6 | 1/10 | 32.4 | 47.9 | 32.4 | 3 |
| 500 | B | 0/6 | 0/10 | 0 | 0 | NA | 2 |
| 500 | D | 1/6 | 1/10 | 32.4 | 47.9 | 32.4 | 3 |
| 500 | E | 2/6 | 2/10 | 34.9 | 50.4 | 30.7 | 3 |
| 500 | G | 2/6 | 2/10 | 34.9 | 50.4 | 30.7 | 3 |
| 1000 | A | 1/6 | 1/10 | 32.4 | 47.9 | 32.4 | 3 |
| 1000 | B | 0/6 | 0/10 | 0 | 0 | NA | 3 |
| 1000 | D | 1/6 | 1/10 | 32.4 | 47.9 | 32.4 | 3 |
| 1000 | E | 2/6 | 2/10 | 34.9 | 50.4 | 30.7 | 3 |
| 1000 | G | 2/6 | 2/10 | 34.9 | 50.4 | 30.7 | 3 |

## Observations
- On this subset, Spatial-only B solves math-dynamic envs from budget25 onward (3/10 construction at 25–100, coverage and hallucination low, 0 timeouts at25–100), whereas baseline A stays 1/10 and pays hallucination 39–53% at budgets25–100. D matches B construction at25–100 (3/10) with better accuracy than A (58.2 vs39.4 at25; 58.8 vs45.2 at50; 48.3 vs43.3 at100) but higher hallucination than B and 1 timeout at50/100. At budgets250–1000 the subset is dominated by timeouts in baseline exploration/hypothesis fits (A 2–3, B 2–3, D/E/G 2–3 of10), and extra budget does not improve hidden discovery smoothly: all configs remain 0–1/10 genuine hidden discovery at B≥100.
- E hybrid first shows +1 hidden discovery at budget100 (1/10 vs A/D0) and 2/10 at 250–1000, but construction stays2/10 with 3 timeouts; no observation reduction and not matched on all100.
- **No 2×/5× reduction in observations to correct discovery is established.** B/D reach math-dynamic solutions with 25 actions on a staged subset where baseline needs more/never; this is promising but sample n=10, timeout-limited at high budget, and does not generalize to hidden mechanisms. Computational fit cost is small (~1.6 ms per Spatial difference fit in controlled experiment), but numpy import/startup and exploration dominate runtime.
- Budget/fairness caveats: Group1 and Group3 both used budget100 real actions; Spatial IR's 96–100/1000-sample synthetic passive trajectories are a different observation model (dense continuous trajectory vs discrete actions) and must not be directly compared. Additional passive samples vs real actions/simulator queries were not separately logged in Phase25 runner beyond counts; observation stream is real environment interactions only (no passive telemetry).
