# Aggressive Counterexample Discovery — Test C

## Setup

Eight misleading behavioral hypotheses derived from learned finite Mealy models, each against the independent real environment SUL (Training seed 20261214), covering all requested defect classes:

| Scenario | Defect class | Environment |
|---|---|---|
| `fs_wrong_actuator` | incorrect actuator behavior | `fs_v1_cap3` |
| `fs_missing_precondition` | missing preconditions | `fs_v1_cap3` |
| `fs_wrong_transition` | incorrect state transitions | `fs_v1_cap3` |
| `hidden_missing_mode` | missing hidden modes | `sm_hidden_after_three` |
| `hidden_wrong_threshold` | incorrect thresholds | `sm_hidden_after_three` |
| `dist_unmodeled_delay` | unmodeled delayed effects | `dist_v3_delay3_hidden` (learned 6-state model with cooldown hidden; explicit cex exists: `enqueue,process×4`, length 5, manually found by BFS) |
| `sw_wrong_terminal` | incorrect terminal behavior | `sw_v1_require_config` |
| `res_wrong_threshold` | incorrect thresholds | `res_v1_cap2` |

12 native equivalence/conformance oracles compared under equal **250 real-action budget**, 0.6 s per-run timeout, 3 seeds (1, 2, 3): `random_walk`, `random_word`, `w_method`, `wp_method`, `random_w_method`, `random_wp_method`, `state_prefix`, `transition_focus`, `cache_based`, `breadth_first`, `pac`, `kway`. `cache_based` was wrapped in AALpy's `CacheSUL` with a small real-trace cache seed. `PerfectKnowledgeEqOracle` and `UserInputEqOracle` were excluded as non-black-box/interactive; `BBCEqOracle` was not evaluated.

Reproduce: `PYTHONPATH=. python experiments/exp_c.py`.

## Results (`results/test_c_counterexample_engine.json`)

24 attempts per oracle (8 scenarios × 3 seeds), 288 runs total, total wall 2.21 s:

| Oracle | Detection rate | Mean actions to cex | Median | Mean cex length | Min length | Aborted tries |
|---|---:|---:|---:|---:|---:|---:|
| `random_w_method` | 21/24 = 0.875 | 53.6 | 27 | 5.05 | 2 | 0 |
| `random_wp_method` | 21/24 = 0.875 | 40.1 | 23 | 7.81 | 2 | 3 budget |
| `state_prefix` | 21/24 = 0.875 | 49.8 | 32 | 6.29 | 2 | 0 |
| `random_walk` | 20/24 = 0.833 | 68.1 | 57 | 11.60 | 2 | 0 |
| `kway` | 18/24 = 0.750 | 39.4 | 34.5 | 7.67 | 3 | 3 budget, 3 time |
| `wp_method` | 18/24 = 0.750 | 52.5 | 16 | **3.17** | 2 | 6 budget |
| `random_word` | 17/24 = 0.708 | 34.2 | 28 | 6.29 | 2 | 0 |
| `cache_based` | 16/24 = 0.667 | 75.6 | 59.5 | 9.06 | 7 | 8 budget |
| `transition_focus` | 15/24 = 0.625 | 35.0 | 16 | 7.00 | 2 | 9 budget |
| `w_method` | 15/24 = 0.625 | 21.6 | 19 | **3.00** | 2 | 9 budget |
| `pac` | 14/24 = 0.583 | 45.9 | 38 | 4.21 | 2 | 0 (fixed query count; weaker detection) |
| `breadth_first` | 11/24 = 0.458 | 67.3 | 42 | 2.91 | 2 | 10 budget |

Correct-model false-rejection check: 2 exact models × 12 oracles × 3 seeds = 72 runs, **0 false rejections**, 37 runs aborted on budget/time before completion (no false cex).

## Per-defect observations

- Easy/local defects (`fs_wrong_actuator`, `hidden_wrong_threshold`, `hidden_missing_mode`) were found by most oracles in 2–6 actions, often minimal length 2–4. Wp-method found the shortest local cexes (`write,write`; `activate×3`; `activate×4`) in 4–22 actions; random-method found length 4.3–6.7 cexes in 9–19 actions for hidden threshold.
- Deeper preconditions (`fs_missing_precondition`, cex length 3) had uneven detection: `wp_method`/`w_method`/`kway`/`random_w_method`/`random_wp_method`/`state_prefix` 100%, `random_word`/`random_walk` etc lower; `transition_focus` missed it completely in 3 seeds at 250 actions.
- Large-alphabet/long-prefix defect (`res_wrong_threshold`, 29-state model, only 3 of 6 oracle families detected it within budget; `wp_method`/`w_method`/`pac`/`breadth_first` failed) illustrates budget/explosion interaction.
- **Hard rare delayed effect**: `dist_unmodeled_delay` had **0/24 detections across all oracles** at 250 actions, despite a known length-5 cex. Its held-out random error rate on our 150×30 evaluation was also 0.0 (rare), confirming that failure to find a cex is **not** evidence of correctness; W-method's state bound assumption (max states set to model size + 2 = 8) and missing transition prefixes omit the hidden cooldown sequence.
- Minimal counterexamples: where detected, shortest observed lengths were 2 for local errors and 3 for precondition/threshold errors; `sw_wrong_terminal` minimum 4 (`configure,install_dep,patch,run_tests`); `dist_unmodeled_delay` known minimum 5. Native oracles return the first mismatch prefix on their test path; there is no native counterexample minimizer/shrinker. W-method/Wp-method provide guarantees only under the stated state bound and complete suite execution; neither holds under budget exhaustion or true hidden-state counts exceeding `m`.

## Qualification status

- **Incorrect-model/bug detection within 250-action budget:** best oracles 87.5% (random_w_method/random_wp_method/state_prefix), not 100%; false acceptance remains for hard delayed mechanisms and some oracle/scenario pairs. **PARTIAL** for general adversarial detection; **PASS at 100% detection** only for the easy/local defect subset.
- **Most efficient strategies on this suite:** `random_w_method` / `random_wp_method` / `state_prefix` for detection rate; `wp_method` / `w_method` for shortest cex when they complete; `random_word` / `transition_focus` for low mean actions among detections; `kway`/W-method are CPU-expensive (`kway` mean 0.085 s vs <1 ms for random oracles).
- **Black-box property checking:** only a DFA model-checking oracle (`IUOBugDfaModelCheckingOracle`) is provided; no general Mealy black-box property checker was found.
- **Do not interpret `None` as universal equivalence**: the hidden-cooldown case directly falsifies that inference.
