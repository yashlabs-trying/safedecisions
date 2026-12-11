# Cost and Amortization

## Measured component costs

| Component | Measurement |
|---|---:|
| SQLite native action (update + rollback) | **6.2 µs** |
| SQLite model transition (in-process) | **17.6 µs** |
| SQLite model compile (111 grounded actions) | **1.87 ms** |
| Git native file modify | **31.5 µs** |
| Git native commit | **20.5 ms** |
| Git native merge | **54.9 ms** |
| Git model transition (in-process) | **0.55 µs** |
| Git model compile | **0.36 ms** |

Sources: `benchspec_{sqlite,git}.json`, `cost_native.json`.

## Search/traversal cost

`plan_stats.json` over the accepted plans:

| Domain | Plans | Mean BFS states expanded | Mean plan length |
|---|---:|---:|---:|
| SQLite | 30 | 9.6 | 1.33 |
| Git | 35 | 5.6 | 1.71 |

## Conceptual model

```
T_native_search  ≈ generated_states × native_action_cost
T_model          = model_build + compile + generated_states × model_step
                   + plan_length × native_validation
```

## SQLite: model is *not* a CPU saver

Using one-step greedy/native dry-run as a baseline:

* native dry-run of ~9.6 explored states ≈ 9.6 × 6.2 µs ≈ **60 µs**
* model search of the same states ≈ 9.6 × 17.6 µs ≈ **169 µs** + 1.87 ms compile

Break-even is **negative**: the SQLite model is slower than native dry-runs because
the uniqueness/FK invariants are O(n²)/O(n). Its value is safety reasoning and
multi-step planning (10 tasks where one-step greedy fails), not saved CPU. Model reuse
across many decisions amortises the 1.9 ms compile, but not the per-step gap.

## Git: model pays back almost immediately

* One native commit = 20.5 ms; one merge = 54.9 ms.
* Model step = 0.55 µs; compile = 0.36 ms.
* Avoiding **one** failed commit/merge pays for model construction hundreds of times
  over. A 2-action plan validated natively costs ~40 ms; searching with the model costs
  microseconds + validation. This is the clear positive case.

## Native executions avoided / used

* SQLite: 25 accepted plans validated with **35** native executions total (mean 1.4).
* Git: 35 accepted plans validated with **60** native executions total (mean 1.7).
* A trial-and-error native strategy would attempt many more actions; the one-step
  greedy baseline succeeded on only 20/40 (SQLite) and 10/40 (Git), demonstrating that
  search removes many failed attempts. We do **not** claim a precise count of avoided
  native calls; the exact search baseline was not implemented.

## Model construction and reuse

* Construction (schema import + spec generation + compile) is milliseconds.
* Reuse across tasks is possible only when the schema/repo shape is unchanged; each
  task here creates a fresh DB/repo but shares the same model family/spec structure.
* Invalidation (schema change, drift) is not implemented; a stale model must be
  rebuilt/revalidated.

## Honest conclusion

Zero-token simulation is not zero-cost. For fast SQLite, native validation is cheaper
per action; SafeDecisions earns its place through planning/verification. For expensive
Git operations, the economics strongly favour the model. The product should target the
latter class of decisions unless SQLite invariants are indexed in Phase 2.
