# Snapshot Search Comparison

## Implementation

Condition E executes permitted actions against **real isolated copies**:
* SQLite: `sqlite3.Connection.backup` to a new in-memory database.
* Git: `git clone` + `git worktree add` + real Git operations.
BFS over snapshots, real goal/invariant checks, 30-node budget per task.

## Results (30 tasks)

| Metric | Planner (A) | Snapshot (E) |
|---|---:|---:|
| Solved | **21/30** | 13/30 |
| Solvable solved | **21/21** | 13/21 |
| Native operations | **34** | **26,718** |
| Snapshots | 319 expansions | 26,746 |
| Wall time | **10.7 s** | 181.2 s |
| Unsafe execution | 0 | 0 |
| False SAFE | 0 | 0 |

Paired: planner wins **8**, snapshot wins **0**, ties 22.

## SQLite (valid comparison)

* Both solve **8/15**.
* Planner: **12 native ops**; snapshot: **23,227 native ops** (~1,900× more).
* Snapshot wall is still sub-second per SQLite task because backups are cheap; the
  operation count and disk churn are the cost.
* No fidelity advantage: real snapshots are exact, but the planner's predictions
  matched native outcomes on supported tasks.

## Git (adapter incomplete)

* Planner solves 13/15; snapshot adapter solves 5/15 and fails multi-step
  commit/isolation tasks despite exhaustive search.
* Root cause is the Git clone/worktree adapter, not evidence that real snapshot search
  is inferior. Git snapshot results are **not used** to claim planner superiority.

## Interpretation

For SQLite, simulation-guided planning uses ~1,900× fewer real exploratory operations
at equal success. For Git, the baseline is incomplete; the comparison is
**CONDITIONAL GO** for simulation advantage, not a universal claim.

## Limitations

* Snapshot budget 30 nodes vs planner expansion cap; not identical.
* Disk I/O not fully instrumented (successful snapshot disk only ~0.27 MB).
* One run; no repeats.
