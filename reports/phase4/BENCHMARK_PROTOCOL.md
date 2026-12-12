# Benchmark Protocol

## Frozen suite

30 new tasks = all executable SQLite/Git configurations not used in Phase 2 or Phase 3.
Manifest: `reports/phase4/raw/phase4_manifest.json` (frozen before evaluation).

* 15 database tasks (SQLite).
* 15 Git tasks.
* Difficulty tag from horizon: moderate/difficult/advanced.
* The requested 5-per-six-category distribution is **not met**: no new filesystem,
  service/process, cross-system, or adversarial generators were built. This is a
  coverage limitation, not a claim.

## Conditions

| ID | Status |
|---|---|
| A Phase 3 native planner | **evaluated**, 30 tasks |
| B generalized planner | same planner; generalization not separately validated |
| C Fast Downward | **evaluated** on 8 encodable Git tasks; 7 excluded |
| D OR-Tools CP-SAT | **evaluated** all 13 supported SQLite tasks; 8/8 solvable, 5/5 infeasible |
| E real snapshot search | **evaluated** all 30; Git adapter repaired |
| F Mini-SWE-Agent | **evaluated** 13 supported SQLite tasks with local Qwen0.5B; DeepSeek untested |
| G planner + DeepSeek goal translation | **UNTESTED** (no translator) |

## Controls

* Same starting snapshots, task goals, action spaces, independent native goal checks.
* Planner budget: 200,000 expansions; snapshot budget: 30 nodes per task.
* Deterministic planner: one process; no model tokens.
* Snapshot SQLite: `sqlite3.Connection.backup`; Git: worktree-pair filesystem copy with metadata relocation.
* Timeout per task: 60 s (snapshot actual max ~27 s).

## Independent verification

SQLite: native rows, FK/unique/CHECK constraints and goal queries.
Git: branch heads, worktree contents, protected-file integrity, native goal queries.
No simulator grades itself.

## Honest limitations

* Planner vs snapshot node budgets differ (planner expansion cap vs 30-node snapshot
  cap); the snapshot cap was necessary to bound Git clone cost.
* Git snapshot adapter failed to solve multi-step commit/isolation tasks despite
  exhaustive search; it is marked incomplete, not used to claim planner superiority on
  Git.
* No repeated runs; one deterministic pass per condition.
