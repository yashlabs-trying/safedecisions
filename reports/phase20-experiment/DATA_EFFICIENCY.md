# Data-Efficiency and Cost Report

## Construction success versus real-action budget

Actual discovery actions are real `execute()` calls; budgets are identical caps. Some runs stop below cap when probe candidates are exhausted.

| Budget | A success | B success | C success | D success |
|---:|---:|---:|---:|---:|
| 10 | 0/24 | **2/24** | 1/24 | 1/24 |
| 25 | 4/24 | **8/24** | 7/24 | 6/24 |
| 50 | 12/24 | 12/24 | 11/24 | 11/24 |
| 100 | 17/24 | 17/24 | 17/24 | 16/24 |

Held-out split success: A/B/C/D = 0/0/0/0 at 10; 1/2/2/2 at 25; 4/4/4/4 at 50; 8/8/8/7 at 100.
Dev split success: A/B/C/D = 0/2/1/1 at 10; 3/6/5/4 at 25; 8/8/7/7 at 50; 9/9/9/9 at 100.

The clearest data-efficiency benefit is B at sparse budgets: dev B finds 2 successes with 10 actions (A 0) and 6 with 25 (A 3); holdout B adds `threshold` at 25 (A needs 50 for it) and doubles overall budget-25 success (4→8/24). At budget 100, B reaches the same 17/24 overall and 8/12 held-out success as A while using fewer real discovery actions on average (74.5 vs 98.4 overall; holdout 82.5 vs 97.5).

## Actual actions used (mean per environment, overall 24 envs)

| Budget | A | B | C | D |
|---:|---:|---:|---:|---:|
| 10 | 9.8 | 10.0 | 10.0 | 10.0 |
| 25 | 24.6 | 23.9 | 24.8 | 25.0 |
| 50 | 49.5 | 45.0 | 48.8 | 49.2 |
| 100 | 98.4 | **74.5** | 93.3 | 96.4 |

All 384 runs total action executions during construction: A 4,376; B 3,684; C 4,246; D 4,334. B uses ~16% fewer real actions than A and ~20% fewer than D while obtaining same high-budget overall success and better sparse-budget success. C/D spend most of their budget on their extra mechanisms without success gains.

## Stage allocation — held-out budget 100 (mean actions per env)

| Config | Exploration | Falsification | Cross-rule | Whole-env | Baseline refinement | Mean discovery actions |
|---|---:|---:|---:|---:|---:|---:|
| A | 38.4 | 0 | 0 | 0 | 59.1 | 97.5 |
| B | 38.4 | 44.1 | 0 | 0 | 0 | 82.5 |
| C | 38.4 | 24.9 | 30.0 | 0 | 0 | 93.3 |
| D | 38.4 | 21.1 | 18.4 | 18.4 | 0 | 96.3 |

At held-out budget 100, C/D use 10.8/13.8 more actions than B while producing lower held-out accuracy (83.0%/82.6% vs B 86.1%) and no more construction success (C 8/12, D 7/12 vs B 8/12). D's whole-env stage used 18.4 actions/env on average and found 99 contradiction events in its stage, but did not improve construction success.

## Separate cost accounting (all 384 runs)

| Config | Discovery actions | Explicit observations | Resets | Snapshots | Restores | Construction CPU | Total CPU (incl. eval) | Per-run peak memory max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 4,376 | 96 | 96 | 755 | 4,586 | 56.98 s | 56.98 s | 1.94 MB |
| B | 3,684 | 96 | 96 | 2,724 | 3,437 | 33.49 s | 33.49 s | 2.45 MB |
| C | 4,246 | 96 | 96 | 3,286 | 3,874 | 50.05 s | 50.05 s | 2.33 MB |
| D | 4,334 | 96 | 96 | 3,374 | 3,501 | 64.83 s | 64.83 s | 2.18 MB |

- `observations` counts explicit `adapter.observe()` calls; each construction initializes once (one reset/observe per run). Action outcomes are counted as actions, not observations.
- Snapshots/restores include internal probe bookkeeping; they are counted separately and are not real-action budget. Hidden/task state is fairly snapshot/restored, including hidden context, but only observed state is returned by `execute()`/`observe()`.
- Verification cost is separate from discovery: every run executes **240 evaluation real actions** (3 independent fresh-world 80-step schedules) and observes 240 states. Across 384 runs this is **92,160 verification actions**, identical for all configurations and budgets. Verification trajectories never consume discovery budget and never resynchronize model state during strict open-loop evaluation.
- Timing: full 384-run benchmark wall time **205.6 s** (within the 45-minute experiment cap); total recorded CPU **205.35 s**. No GPU/LLM/paid APIs.
- Memory: per-run `tracemalloc` peak max 2.45 MB (B); mean peaks are in `raw/phase20_summaries.json`. This measures Python-side allocations in the benchmark process, not OS RSS of the Rust core (which is unchanged and unused during discovery).

## Data-efficiency conclusion

B improves the discovery-actions-versus-success frontier at 10 and 25 real actions and at budget 100 uses fewer actions for equal success. C/D do not improve the frontier: they consume additional real actions and slightly reduce useful coverage/success. The evaluation does not require excessive observations for B within this benchmark (max 100 discovery actions per env); hidden-state construction remains impossible at every budget/config, so the low-data win does not translate into solved hidden environments.
