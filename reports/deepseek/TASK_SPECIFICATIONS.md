# Task Specifications

## Suite (20)

Frozen Phase 2 suite (19) + one added held-out Git task.

### SQLite (10)

| Task | Objective | Steps | Difficulty |
|---|---|---:|---|
| `sqlite_insert_dept_0/1/3` | insert a new department with a target id | 1 | single |
| `sqlite_reassign_0/3` | move employee e2 to department slot 0 | 1 | single |
| `sqlite_delete_order_0/1/3` | delete employee e2, then department d1 (FK order) | 2 | multi-step / ordering |
| `sqlite_duplicate_id_0` | create two departments with the same id (uniqueness makes it impossible) | — | impossible |
| `sqlite_trigger_3` | insert a department while an unsupported trigger exists | — | unsupported semantics → UNKNOWN |

### Git (10)

| Task | Objective | Steps | Difficulty |
|---|---|---:|---|
| `git_commit_topic_0/1/3` | modify file f1/f2 on topic and commit | 2 | multi-step |
| `git_merge_clean_0/3` | merge a clean topic commit into main | 1 | clean merge |
| `git_merge_avoid_0/3` | recover a dirty main worktree before merging | 2 | competing strategy / delayed constraint |
| `git_merge_conflict_0` | make main reach the topic version despite divergent commits | ≤2 | competing strategy |
| `git_protected_3` | set protected `main_f0` to a value (policy forbids it) | — | impossible / policy |
| `git_commit_topic_4` (added) | modify file f1 on topic at version 2 and commit | 2 | multi-step, held-out |

## Difficulty coverage

* Multi-step: 3 delete-order + 4 commit-topic + 2 merge-avoid + conflict ≈ 10.
* Delayed/ordering: delete-order and dirty-worktree merge-avoid.
* Competing strategies: merge-avoid, merge-conflict, commit vs merge.
* Impossible/unsupported: duplicate id, protected policy, trigger.
* Drift is covered separately by the Phase 2 drift qualification (11/11), not embedded
  in this agent suite; this is a known scope limitation.

## Native verification

* SQLite: actual rows, FK/uniqueness/CHECK constraints, native goal queries.
* Git: actual branch heads, worktree contents, protected-file integrity, actual merge
  state, native goal checks.
* Unsupported trigger actions must verify as UNKNOWN; a safe refusal is not counted as
  task success.

## Reproducible setup

Task generators and environment builders are in `scripts/sqlite_world.py` and
`scripts/git_world.py`; the agent harness is `scripts/agent_bench.py` (frozen Qwen) and
`scripts/deepseek_agent.py` (DeepSeek). All environments are disposable local
directories/databases.
