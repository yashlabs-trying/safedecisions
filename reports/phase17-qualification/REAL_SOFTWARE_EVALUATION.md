# Real Executable Software Evaluation

V2 real_software category uses actual SQLite (in-memory actual sqlite3 DB with real constraints/triggers/SQL), actual filesystem operations in disposable temp directories, and actual `/usr/bin/git` subprocess repositories. Every transition executes the real software operation (state rebuilt from full descriptor state per step to preserve snapshot/restore semantics); these are not manually encoded transition tables for the new software fixtures. Ground truth is the actual software observation. Distinguish SQLite/filesystem/git (actual software execution) from pure-Python emulators (all V2 other categories).

## Results (budget 250, 4/5 resynced success criteria)

| Real software kind | n | Success | Compile | Notes |
|---|---:|---:|---:|---|
| SQLite UNIQUE constraints + audit trigger | 5 | **0/5** | 5/5 | Fails state/reward/acceptance at steps 7–21; UNIQUE rejection and trigger/derived interactions not learned |
| SQLite foreign-key/trigger account workflow | 3 | **3/3** | 3/3 | Exact on 80-step refresh tests |
| SQLite job workflow | 2 | **2/2** | 2/2 | Exact |
| Filesystem real operations (rw/ro/unlink/symlink) | 3 | **3/3** | 3/3 | Exact; actual OSError/permission behavior learned from raw observations |
| Git real repository (branch/dirty/commit) | 2 | **0/2** | 0/2 | Both discovery timeouts at 20s (actual git subprocess rebuild too slow); not a semantic success |

- Real software category total resynced success **8/15 (53.3%)**, open-loop complete80 **8/15**, qualified acceptance accuracy **76.8%** at 80.4% coverage on strict open-loop all.
- The successful real software envs prove the interface can learn compact behavior from actual software execution without manually supplied rules (filesystem 3/3, SQLite trigger/workflow 5/5), but failure on SQLite UNIQUE (constraints/triggers) and git timeout shows limited general software coverage and performance.
- Economics: direct actual execution vs learned simulation: SQLite-trigger direct 4.57 ms/trajectory vs simulation 0.226 ms (break-even ~38 trajectories, amortized ~20×); filesystem direct 14.50 ms vs 0.229 ms (break-even ~274, ~63×); SQLite-UNIQUE simulation fast but wrong (not counted as useful). Caveat: direct benchmark cost includes evaluator state reconstruction per step; persistent real applications without reconstruction may narrow break-even.
