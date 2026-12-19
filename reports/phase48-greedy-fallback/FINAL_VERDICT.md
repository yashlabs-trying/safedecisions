# Phase 48 — Greedy + plateau fallback verdict

## 1. Diagnostic replay of the 25-action DAFD7 plan
The offline hidden-contact BFS path was replayed through legal public QFSVC interactions via the probe adapter (`raw/plan_replay_DAFD7`): **25 test actions, official reward 1.0, goal confirmed, zero mismatches** (`results.csv`: QFSVC planning, interaction steps 10, test steps 25, reward 1.0). So the contact-clearing strategy is physically achievable in the real environment, not just in the learned model.

## 2. Greedy with one fallback
When greedy returns no strictly improving action (the DAFD7 flat-score plateau after red hides under gold), the adapter now invokes a bounded fallback search through the plateau, executes **one** action, compares expected visible next state with actual, records any contradiction, and replans. The first fallback call on DAFD7 (hidden state after `left`, mismatch 10) found a 19-action remainder in 32,265 nodes (0.93 s locally; no node/time limit reached). The live independent run executed **25 total planning actions**, reached official DAFD7 goal, and recorded **0 fallback contradictions**. BY4YK remained untouched: greedy solved it in 2 actions (`right`, `down`), reward +1.

| Run | Official goals /20 | BY4YK | DAFD7 | Gained / lost | Median actions | Median / p95 wall | sum wall |
|---|---:|---|---:|---|---:|---|---:|
| Baseline Phase46 greedy (B) | **1** | solved +1 | 0 | — | 20 | 0.734 / 1.202 s | 15.78 s |
| Greedy + plateau fallback | **2** | retained +1 | **solved +1** | **+1 (DAFD7)** / 0 | 20 | 0.704 / 1.22 s (approx; see analysis exact) | 20.62 s |

Milestone **met: retain BY4YK + reach 2/20**; official public planning raw points improved **1 → 2** (5% → 10%). DAFD7 was the only gain; no losses; the other 18 tasks remain zero. Development case DAFD7 is separated above; the other 19 contribute BY4YK +1 and 0 additional goals.

## 3. First mismatch / failure notes
- **Diagnostic replay:** none — the 25-action public interaction sequence reached goal exactly.
- **Independent fallback:** prediction/observation contradictions **0**; fallback engaged at tick7 after the hidden-state plateau; greedy still handled BY4YK and interim improving moves. At plateau steps requiring flat score, fallback supplied the next action and replanned each tick; final `noop`/left sequence consumed last gold and reached goal.
- **Preserved failed runs:** `raw/planning_fallback` (agent import error), `raw/planning_fallback_v2` (fast fallback not reached due subclass bug), `raw/planning_fallback_v3` (fast fallback argument order swapped, so rules received action names; preserved). `raw/planning_fallback_v4` is the valid run.

## 4. Implementation/artifacts
- `phase48/adapter.py`: Phase46 B greedy unchanged; when `chosen is None` on plateau, calls `fallback_fast_contact` (single controlled visible/hidden object + static target colors, one-action hidden overlap) then bounded generic fallback; records predicted-vs-actual contradiction; executes one action/replans. Generic; no task IDs/answers/coordinates.
- `phase48/fallback.py`: fast BFS over `(hidden/visible ctrl position, remaining target cells, hidden cover)` plus bounded generic BFS; returns first action and path/search stats.
- `raw/planning_fallback_v4` durable SQLite, `raw/plan_replay_DAFD7`, `analysis.json`, `per_task.json`, `phase48/run_tasks.py`, `freeze.json`.
Reproduce: `PYTHONPATH=phase48-worktree:autumnbench-pilot python phase48/run_tasks.py --out <dir> --arms F --families planning --policy fallback`.
