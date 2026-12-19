# Phase 49 — All remaining planning worlds verdict

**We attempted all 18/18 previously unsolved worlds. The frozen agent scored 2/20 (2 raw points), gaining 0 and losing 0. No fix transferred to an additional world (0 confirmed new goals); the strongest validated component remains Phase48 greedy + DAFD7 plateau fallback, which independently preserves both known wins.**

## Score and comparison
| Metric | Phase 48 | Phase 49 final |
|---|---:|---:|
| Official planning goals | 2/20 | **2/20** |
| BY4YK and DAFD7 retained | 2/2 | **2/2** |
| Previously unsolved worlds gained | 0/18 | **0/18** |
| Median real planning actions | 20 | **20** |
| Median / p95 task wall | 0.701 / 2.066 s | **0.710 / 2.086 s** |
| Total wall (20 tasks) | 20.62 s | **20.85 s** |

Gained IDs: none; lost IDs: none. BY4YK (2 actions) and DAFD7 (25 actions, 0 fallback contradictions) retained. All other 18 remain `submitted_zero`/quit with 0. Final valid run: `raw/planning_final_v3` with exact Phase48 configuration (`phase49/adapter.py` delegates to `Phase48AdapterServicer`). Per-task rows in `per_task.json`/`failure_matrix.csv`; raw and trace links included.

## Audit groups of the 18 failures (from Phase48 v4/Phase49 rows)
- **Zero-action immediate quit (6):** `59P4Q`, `MCS9F`, `Q42JF`, `QCP42`, `XKZMV`, `YRBTZ` — planner had no improving model action and fallback returned none within limit; no real planning action was taken. Legal moves and most budget remained; next distinguishing test is an exploratory evidence-collection action sequence on one representative, then refit.
- **Empty learned model / no contact rule (12 overlapping):** `2MF5W`, `C5ADN`, `J8BRV`, `MCS9F`, `Q42JF`, `QCP42`, `X388P`, `X53FB`, `XKZMV`, `Y59YE`, `YRBTZ`, `YXXD3` have `survivors=0` after fixed exploration/contact variants; fallback cannot search without a transition rule. Some with survivors (`6ZTQ9` 2, `ABJQM` 18, `PQF7W` 12, `TSERE` 6) still have no progressing action/fallback path.
- **Centroid/no-mismatch progress loops (remaining failures):** `6ZTQ9`, `ABJQM`, `C5ADN`, `J8BRV`, `PQF7W`, `TSERE`, `X388P`, `X53FB`, `XMNH7`, `Y59YE`, `YXXD3` — greedy/centroid repeats actions while mismatch stays flat or changes only transiently; no goal.

## What was tried and why final retained Phase48
1. **v1 online planning-evidence refit + plateau-triggered fallback:** every move updated the learned rule pool from the planning episode; fallback forced after 3 stagnant steps. Result: DAFD7 regressed (online merge changed action6 from `left` contact to `right`, then fallback did not trigger), 3 tasks timed out at 180 s, only BY4YK scored1/20. Preserved `raw/planning_v1`.
2. **v2 smaller fallback/time cap and attempt cap:** still broke DAFD7 (only BY4YK, 1/20), two timeouts (`XKZMV` 424 actions, `Y59YE` 292 actions). Preserved `raw/planning_v2` and pre-revert adapter in `attempts/adapter_v2_online_plateau.py`.
3. **Final v3:** no general online/plateau change had positive transfer without breaking the known wins; reverted solver to the validated Phase48 config and ran all20 once; 2/20. **Attribution:** DAFD7's goal is attributable to Phase48 fallback search (25 actions, 0 contradictions); no Phase49 fix earned a goal.

## Remaining blockers and next experiment
Strongest supported blocker: **missing/incorrect learned transition models before fallback**—12/18 failures have empty survivor pools after fixed exploration, so fallback search has nothing to plan with. Next discriminating experiment: on one representative empty-model task (e.g., `59P4Q`), run a diagnostic legal sequence through the real environment, log observed object/action effects, and compare whether a richer generic effect learner (click-select/color/push/contact) can build a model before consuming planning budget; do not enable online planning refit globally until it preserves DAFD7 and BY4YK. No task IDs/coords/hidden rules were added to solver logic; failed attempts and diagnostics are isolated from scored final config.

Artifacts: `analysis.json`, `per_task.json`, `failure_matrix.csv`, `raw/planning_v1`, `raw/planning_v2`, `raw/planning_final_v3`, `attempts/`, `phase49/adapter.py`, `phase49/run_tasks.py`, `freeze.json`.
