# Experiment Selection and Scoring
## Strategies compared (historical21, fixed candidates, budgets0–100)
| Strategy | Complete80 (21) | Complete1000 | Selected | Unnecessary abstention | Mean real actions |
|---|---:|---:|---:|---:|---:|
| A original Phase25 D | 20 | 17 | 21 | 0 | 0 |
| B random candidate | 9–15 (seed/budget) | 6–12 | 21 | 0 | 0 |
| C simplest complexity | 20 | 17 | 21 | 0 | 0 |
| D existing validation/static | 20 | 17 | 21 | 0 | 0 |
| E QBC (budget≥5) | 20 | 17 | 21 | 0 | 1.57 |
| F pairwise shortest distinguishing | 20 | 17 | 21 | 0 | 1.57 |
| G collision prefix+suffix | 20 | 17 | 21 | 0 | 2.14 |
| H reachability/adaptive | 20 | 17 | 21 | 0 | 1.57 |
| I full AAMI | 20 | 17 | 21 | 0 | 1.57 |
| J oracle | 20 | 17 | 21 | 0 | 0 |
At budget0 E/F/G/H/I only6/21 complete80, 14 unnecessary abstentions, 7 selected; at budget5 all active reach20/21. Full strategy details per budget in `raw/dual_selection_results.json`.
## Utility definition
Experiment utility estimated as expected candidate elimination / real-action cost; with2 deterministic candidates, a distinguishing sequence eliminates exactly one on matching observation, so shortest sequence is optimal. Collision/pairwise sequences length1.57 avg; adaptive early stop no aggregate saving; collision cost higher. QBC with2 candidates equals pairwise utility. Risk-weighted/noisy experiments not tested (deterministic benchmark); stochastic envs not in dual subset.
## Interpretation
The new selectors match oracle ceiling on the historical subset with ~1.6 actions; they do not beat a zero-action simplest/original heuristic because candidate order/type already reveals the better model via complexity. No evidence of selection strategy superiority on this subset. On fresh sealed26, only4 envs have2 candidates; all selectors tie at7/30=oracle; no information-per-action superiority can be established. Existing Phase24/25 schedulers didn't improve D/vs baseline; AAMI active selection is effective when correct candidates exist, but benefit is bounded by candidate quality and simple priors.
