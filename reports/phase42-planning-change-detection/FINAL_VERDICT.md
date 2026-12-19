# Phase 42 — Planning and change-detection V1 verdict

| Result | Baseline | V1 | Net change |
|---|---:|---:|---:|
| Planning raw points /20 | 0 | 0 | 0 |
| Change detection raw points /20 | −20 | −4 | **+16** |
| Frozen MFP raw points /20 | −1 | −1 | 0 |
| **Public total raw points /60** | **−21** | **−5** | **+16** |
| End-to-end wall time | 38.26 s | 41.74 s | +3.48 s |

**Plain language:** **0 points came from goals reached; 0 points came from correct or partially credited change reports; 16 points came from avoiding penalties** (CD went from 20 wrong submissions to 16 abstentions plus 4 wrong submissions). The largest remaining planning/CD loss is the **4 CD false-positive submissions** (`33ZXH`, `4M9TY`, `CRESG`, `NNNNZ`, −1 each). The **always-abstain CD control scored 0 raw points**, 4 points better than V1, at 14.82 s for 20 CD tasks vs V1's 13.98 s; **drop the V1 CD submit policy in favor of abstention** until it is fixed. Runner startup/environment initialization dominates wall time (~0.5–0.6 s per task); speeding the solver/search would not change any outcome because planning reached no goal and the four CD detector positives were wrong. The Phase target **+28/40 was missed**; V1 delivered +16 net, and pure abstention accounts for +20 of the available penalty recovery.

## What was run
- Worktree/branch `research/phase42-planning-change-detection-v1` from `e32a99f`; official MARAProtocol runner pinned `d0d4e9251151778415cc5195c5dfb8296a5ded24`, public manifest 60 tasks, seed 0, text render, 100-action project ceiling, interactive fixed 10-action exploration, frozen MFP. Baseline is frozen `phase39/full_adapter.py`; V1 is `phase42/adapter.py`.
- **Baseline reproduced exactly:** planning 0 (20 quit), CD −20 (20 wrong frame0 submits), MFP −1 (19 UNKNOWN, `6AM85` wrong); total −21. V1 MFP is per-task identical to baseline.
- **Fair-run preservation:** valid V1 is `raw/full_public_v3`. `raw/full_public_v1` (CD routed interactive phase into detector, all quit0) and `raw/full_public_v2` (4 changed tasks stuck resending `choose_frame`, ended at step501 with no submission outcome) are preserved as invalid/failed run IDs, not used for scoring. Freeze and repair history in `freeze.json`; code commits `0f9e49e`, `7e094d9`, plus final evidence commit.
- **Controls/diagnostics:** `raw/control_cd_abstain_v3` (20 quit0, raw 0) and `raw/control_cd_first_mismatch_v3` (raw −4, identical to V1; confirmation noop added no measured value). **Not completed within the timebox:** fresh local synthetic planning/CD controls, greedy one-step planner comparison, and the privileged known-model diagnostic. These are gaps, not passes. Solver-internal node/candidate and stage timings were not separately instrumented; `planning_record.json`, phase42 events, per-task wall/CPU and RSS are preserved.

## Solver V1 behavior
- **Planning:** parsed goal/mask, ran model-BFS depth≤3/nodes≤400 using surviving bridge rules from exploration, then one-step model improvement/centroid heuristic, one real action replanning. On all 20 public tasks it found no supported path to the goal within the cap and emitted `quit` for 0. Failure is **inadequate learned model / unsupported task mechanics**, not an observed serialization or goal-parse error; exact learned-model vs search attribution is UNRESOLVED because the privileged known-model diagnostic/greedy baseline was not run. **Decision: revise** (keep the goal-check/search scaffolding, drop on public until a transferable transition model exists).
- **Change detection V1:** in the real CD test phase sent up to 15 legal `noop`s, compared visible grids with the initial frame, selected earliest changed frame after one confirmation noop, sent `I found the change!`, `choose_frame_{first_change}`, `Submit choice`. 16 tasks saw no grid change under noops and quit0; 4 (`33ZXH`, `4M9TY`, `CRESG`, `NNNNZ`) observed a normal-frame change/first mismatch and submitted a frame that scored −1. **Decision: drop V1 detector from scored policy; retain always-abstain CD (0 raw)**. **One next fix:** do not treat a noop-grid difference as a confirmed defect—replay the frozen pre-change rule on the specific action and location, confirm on a second distinguishing action, and abstain unless submitted-frame prediction matches the trigger offset; use `4M9TY`/`33ZXH` traces as replay witnesses and require zero negative CD submissions before re-enabling.
- **MFP:** frozen baseline retained unchanged; no claim of improvement.

## Artifacts
`analysis.json` (scorecards/controls/limitations), `per_task.json` and `failure_matrix.csv` (60 rows: baseline/V1 reward, category, submission/reason, delta, wall, plan actions, CD tick, first event, failure, trace dir), `raw/full_public_baseline`, `raw/full_public_v3`, control dirs, `freeze.json`, `phase42/adapter.py`, `phase42/run_tasks.py`. Reproduction:
```bash
cd /Users/harshvardhansinghshekhawat/phase42-planning-change-detection
PYTHONPATH=.:/Users/harshvardhansinghshekhawat/autumnbench-pilot /Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python phase42/run_tasks.py --out <new_run_dir> --arms V1 --policy v1
```
