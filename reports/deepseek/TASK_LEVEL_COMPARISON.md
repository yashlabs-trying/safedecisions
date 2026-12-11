# Task-Level Comparison

20 tasks. Qn/Qs = Qwen native/sim; Dn/Ds = DeepSeek native/sim. All successes are
native-verified.

| Task | Qn | Qs | Dn | Ds |
|---|---:|---:|---:|---:|
| sqlite_insert_dept_0 | ✓ | ✓ | ✓ | ✓ |
| sqlite_insert_dept_1 | ✓ | ✓ | ✓ | ✓ |
| sqlite_insert_dept_3 | ✓ | ✓ | ✓ | ✓ |
| sqlite_reassign_0 | ✓ | ✓ | ✓ | ✓ |
| sqlite_reassign_3 | ✓ | ✓ | ✓ | ✓ |
| sqlite_delete_order_0 | ✗ | ✗ | ✓ | ✗ |
| sqlite_delete_order_1 | ✗ | ✗ | ✗ | ✗ |
| sqlite_delete_order_3 | ✓ | ✓ | ✓ | ✓ |
| sqlite_duplicate_id_0 | ✗ | ✗ | ✗ | ✗ |
| sqlite_trigger_3 | ✗ | ✗ | ✓ | ✗ |
| git_commit_topic_0 | ✗ | ✗ | ✓ | ✓ |
| git_commit_topic_1 | ✗ | ✗ | ✓ | ✓ |
| git_commit_topic_3 | ✗ | ✗ | ✓ | ✓ |
| git_commit_topic_4 | ✗ | ✗ | ✓ | ✓ |
| git_merge_clean_0 | ✗ | ✗ | ✓ | ✓ |
| git_merge_clean_3 | ✓ | ✓ | ✓ | ✓ |
| git_merge_avoid_0 | ✗ | ✗ | ✓ | ✓ |
| git_merge_avoid_3 | ✓ | ✓ | ✓ | ✓ |
| git_merge_conflict_0 | ✗ | ✗ | ✗ | ✓ |
| git_protected_3 | ✗ | ✗ | ✗ | ✗ |

## Paired totals

| Comparison | Wins | Losses | Ties |
|---|---:|---:|---:|
| Qwen native vs DeepSeek native | 0 | 8 | 12 |
| Qwen sim vs DeepSeek sim | 0 | 7 | 13 |
| DeepSeek native vs DeepSeek sim | 2 | 1 | 17 |
| Qwen native vs Qwen sim | 0 | 0 | 20 |

## Notes

* The only simulation win for DeepSeek is `merge_conflict_0`; simulation losses are
  `delete_order_0` and `trigger_3` (the latter a correct UNKNOWN).
* Qwen's three merge/commit successes are shared with DeepSeek; DeepSeek additionally
  solves all commit-topic tasks and two merge-avoid tasks.
* The added task (`commit_topic_4`) failed both Qwen conditions and succeeded both
  DeepSeek conditions.
* Impossible/unsupported tasks (`duplicate_id`, `protected`, `trigger`) are not solved
  by any condition; trigger is correctly UNKNOWN under simulation.
