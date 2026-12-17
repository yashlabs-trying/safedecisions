# Timing profile

- One-time engineering/setup (branch/worktree, adapter, synthetic fixtures, freeze + failed v1 harness bug): 3.81 min (228.5 s) to repaired v2 launch
- Repaired v2 end-to-end task execution: 40.045 s wall (40.1 s), CPU sum 39.734 s
- Total end-to-end through v2 completion: ~4.48 min (setup228.5s + v2 40.1s); failed v1 run 79.8s preserved separately
- Per-task wall median 0.6338s, p95 0.9564s, max 1.0485s; CPU median 0.6299s, p95 0.9523s, max 1.0442s
- Peak child RSS (macOS ru_maxrss bytes): 150126592 bytes = 143.17 MiB

## Stage proxies from frozen adapter event epochs

- Runner startup + Hydra/protobuf + env initialization + process teardown: total 34.166s, median 0.5777s (85.3% of wall)
- Exploration, env stepping, grid decoding/differencing/protocol actions: total 5.294s, median 0.0466s (13.2%)
- Test-phase playback/candidate fitting/filtering/prediction/submission: total 0.576s, median 0.0073s (1.4%)
- Logging/checkpointing/serialization: embedded in subprocess/adapter active time; DB commit <0.2s total; not separately timed.

## By outcome

| Outcome | n | Wall median (s) | Wall p95 (s) | CPU median (s) |
|---|---:|---:|---:|---:|
| submitted_negative | 21 | 0.6203 | 0.9116 | 0.6162 |
| submitted_zero | 20 | 0.6254 | 0.9563 | 0.6218 |
| unknown_no_submission | 19 | 0.6549 | 0.9581 | 0.6468 |

## Bottlenecks and scaling
- 85.3% of wall is per-task official runner startup/env import (Hydra+protobuf+interpreter), not learner inference; startup recurs every task and dominates all families (median ~0.578s).
- Exploration/protocol ~13.2% (~0.047s median), modest scaling with frame/action count (max wall1.049s for 117-frame MFP vs median0.634s).
- Test inference/submission ~1.4% (~0.007s median); candidate fit is tiny at these grid sizes. Early UNKNOWN after empty pool saves almost nothing end-to-end (UNKNOWN wall median0.655s vs scored wrong0.620s vs planning zero0.625s): do not present early abstention as fast successful inference.
- Peak RSS ~143MiB child max dominated by official runner/Python imports, not candidate count; grid sizes 16x16 in pilot/tasks; no measured speed advantage from our learner.
