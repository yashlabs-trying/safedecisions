# Data Efficiency on Independent V2 Benchmark

12 stratified environments (2 per category) × budgets 0,1,5,10,20,50,100,250, active (hybrid) vs random exploration, matching same discovery/validation code.

| Budget | Active success % | Active raw acc | Active qual cov | Active qual acc | Active silent | Random success % | Random raw acc | Random qual cov | Random qual acc | Random silent |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| 1 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| 5 | 8.3% | 24.7% | 44.4% | 38.5% | 61.5% | 8.3% | 26.9% | 58.3% | 39.1% | 60.9% |
| 10 | 8.3% | 46.2% | 58.9% | 66.5% | 33.5% | 8.3% | 41.4% | 68.5% | 53.0% | 47.0% |
| 20 | 8.3% | 54.1% | 62.9% | 66.4% | 33.6% | 8.3% | 55.2% | 72.7% | 65.8% | 34.2% |
| 50 | 8.3% | 64.1% | 86.1% | 72.7% | 27.3% | 8.3% | 64.8% | 74.9% | 75.4% | 24.6% |
| 100 | 16.7% | 74.7% | 77.7% | 86.7% | 13.3% | 8.3% | 75.0% | 87.6% | 84.3% | 15.7% |
| 250 | 16.7% | 83.8% | 77.4% | 94.7% | 5.3% | 16.7% | 75.1% | 68.0% | 94.1% | 5.9% |

- Active exploration modestly improves raw accuracy over random at 50–250 (e.g. 250: 83.8% vs 75.1%), but success remains low (2/12 at 250; 2 timeouts at 250 active, 1 random). Active plan/reset/observation counts are included in `v2_budget_curve.json` (actions, interactions, wall); counters distinguish resets/observations/metadata/actions.
- At 0/1 actions no useful construction (0 success, 100% raw hallucination when unqualified model emitted; qualified coverage 0).
- Best useful point measured: active budget 250 → 2/12 strict complete; qualified accepted accuracy 94.7% at 77.4% coverage, silent hallucination 5.3%. Target 99.95% / <0.1% not approached.
- Minimal data answer: on this harder benchmark, approximately hundreds of interactions are needed for a subset; even 250 actions gives only 16.7% strict success on this stratified subset. Many environments need much more or different representation.
- Direct execution cost comparisons: see Performance and Economics; for simple in-memory environments direct execution is cheaper than construction+simulation; for expensive real software, break-even ~38–274 80-step trajectories.
