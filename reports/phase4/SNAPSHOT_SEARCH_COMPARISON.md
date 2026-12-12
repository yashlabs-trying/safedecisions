# Snapshot Search Comparison

## Implementation

Condition E executes permitted actions against **real isolated copies**:
* SQLite: `sqlite3.Connection.backup` to a new in-memory database.
* Git: filesystem copy of the `main`/`topic` worktree pair with worktree
  metadata relocation, preserving uncommitted files and index state.
BFS over snapshots, real goal/invariant checks, 30-node budget per task.

## Results (30 tasks)

| Metric | Planner (A) | Snapshot (E) |
|---|---:|---:|
| Solved | **21/30** | **21/30** |
| Solvable solved | **21/21** | **21/21** |
| Native operations | **34** | **24,766** |
| Snapshots | 319 expansions | 24,794 |
| Wall time | **10.7 s** | 49.7 s |
| Unsafe execution | 0 | 0 |
| False SAFE | 0 | 0 |
| Successful-snapshot disk | — | ~470 KB |

Paired: planner wins **0**, snapshot wins **0**, ties **21**; both correctly fail the
same 9 tasks (7 no-plan, 2 unsupported/UNKNOWN).

## SQLite (valid comparison)

* Both solve **8/15**.
* Planner: **12 native ops**; snapshot: **23,227 native ops** (~1,936× more).
* Snapshot wall is still sub-second per SQLite task because backups are cheap; the
  operation count and disk churn are the cost.
* No fidelity advantage: real snapshots are exact, but the planner's predictions
  matched native outcomes on supported tasks.

## Git (adapter repaired)

* Both solve **13/15** after replacing Git-clone cloning with worktree-preserving
  directory copies.
* Planner: **22 native ops**; snapshot: **1,539 native ops** (~70× more).
* The earlier Git defect was real: `git clone` + `worktree add` rebuilt from `HEAD`,
  discarding uncommitted worktree changes and breaking multi-step commit/isolation
  plans. The repaired adapter preserves the full worktree/index state.
* Snapshot Git wall is ~47.8 s vs planner's negligible share of 10.7 s.

## Interpretation

On the full 30-task Phase 4 suite, real snapshot search reaches the **same 21
solutions** as simulation-guided planning, but uses **~728× more real exploratory
operations** (24,766 vs 34) and **~4.6× more wall time** (49.7 s vs 10.7 s). The
SQLite-only advantage is ~1,900× in operations; Git shows ~70×.

This supports a **GO** for the simulation advantage on the measured SQLite/Git
subset, not a universal claim.

## Limitations

* Snapshot budget 30 nodes vs planner expansion cap; not identical budgets.
* Disk I/O not fully instrumented beyond successful-snapshot bytes.
* One run; no repeats or confidence intervals.
* Only SQLite/Git; no filesystem, service, or cross-system tasks.
