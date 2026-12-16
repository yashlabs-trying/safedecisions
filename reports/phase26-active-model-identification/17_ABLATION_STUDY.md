# Ablation Study (Historical21, budget≥5 unless noted)
| Configuration/component | Complete80 | Complete1000 | Mean actions | Avoidable false sel | Notes |
|---|---:|---:|---:|---:|---|
| A original Phase25 D selector | 20 | 17 | 0 | 0 | already oracle-completable selection |
| B random candidate | 11–15 | 6–12 | 0 | 5–11 | bad baseline |
| C simplest candidate | 20 | 17 | 0 | 0 | lower-complexity spatial picks same20 |
| D static existing validation heuristic | 20 | 17 | 0 | 0 | all candidates fit evidence; same as simplest |
| E QBC (full distinguishing seq) | 20 | 17 | 1.57 | 0 | same as pairwise with2 candidates |
| F pairwise shortest sequence | 20 | 17 | 1.57 | 0 | resolves14/21; bounded-eq fallback7 |
| G collision prefix+suffix | 20 | 17 | 2.14 | 0 | more expensive, same result; collision logs8 envs |
| H reachability adaptive early stop | 20 | 17 | 1.57 | 0 | no aggregate saving vs pairwise |
| I full AAMI (adaptive+cache+fallback) | 20 | 17 | 1.57 | 0 | same ceiling; budget0 loses14 to abstention |
| J oracle | 20 | 17 | 0 | 0 | upper bound; same as A/C |
- **Largest contributor:** none of the active components improved beyond zero-action original/simplest on historical subset; the main practical contribution is F/H/I reach the oracle ceiling with~1.6 real actions when candidates disagree, and correctly abstain/reject when all candidates eliminated. On fresh sealed26 all methods tie7/30 complete80; no ablation separation possible because only4 environments have2 candidates. Rival/missing-hypothesis/semantic components not implemented, so no ablation results for G–I mechanisms beyond selection.
