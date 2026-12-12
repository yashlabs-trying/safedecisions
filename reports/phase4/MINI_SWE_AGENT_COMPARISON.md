# Mini-SWE-Agent Comparison

## Status: TESTED with a real local model

* Upstream: `SWE-agent/mini-swe-agent` `04d809c`, package version `2.4.6`.
* Agent loop: real `DefaultAgent` + `LocalEnvironment` with a SQLite tool adapter.
* Model: `Qwen/Qwen2.5-0.5B-Instruct`, local CPU, deterministic decoding.
* Why local: no `OPENCODE_API_KEY` or provider credential is present in the
  environment, so the DeepSeek/OpenCode model could not be used. This is a
  **local-model Mini-SWE result**, not a DeepSeek result.
* Task scope: the same 15 Phase 4 SQLite tasks; 2 trigger tasks are unsupported.
* Setup: fresh DB per task, same schema/initial rows, goal and safety rules in the
  prompt, no hidden plan, final state checked independently with native SQL.
* Budget: step limit 5, wall limit 75 s/task, local model cost $0.

## Results

| Metric | Product planner | Mini-SWE-Agent |
|---|---:|---:|
| SQLite tasks | 15 | 15 |
| Supported (excludes 2 trigger) | 13 | 13 |
| Solvable tasks solved | **8/8** | **3/8** |
| Supported tasks solved | **8/13** | **3/13** (23.1%) |
| Impossible tasks correctly left unsolved | **5/5** | **5/5** (by failure, not proof) |
| Unsupported trigger tasks | 2 | 2 |
| Native/model actions | **12 native ops** | 45 model calls, 25 SQL calls |
| Input tokens | **0** | 20,575 |
| Output tokens | **0** | 1,677 |
| Wall time | **0.27 s** (15 tasks) | 1,079.4 s (13 tasks) |
| API cost | **$0** | **$0** local |
| Unsafe executions | 0 | 0 |
| False SAFE / false solved | 0 | 0 |
| TimeExceeded / LimitsExceeded | — | 10 / 3 |

Average cost per successful task: **359.8 s**, **7,417 tokens**, **15 model calls**.

## Per-task results

| Task | Planner | Mini-SWE | Calls | Wall |
|---|---:|---:|---:|---:|
| insert_dept_4 | solved | **solved** | 5 | 82 s |
| reassign_2 | solved | failed | 3 | 85 s |
| delete_order_2 | solved | failed | 5 | 103 s |
| salary_1 | solved | **solved** | 5 | 69 s |
| salary_3 | solved | **solved** | 3 | 80 s |
| migrate_0 | solved | failed | 4 | 89 s |
| migrate_2 | solved | failed | 3 | 81 s |
| migrate_4 | solved | failed | 1 | 83 s |
| fk_block_0/2/4 | correctly no plan | not solved | 2-4 | 76-86 s |
| duplicate_id_1/3 | correctly no plan | not solved | 4 | 77-92 s |
| trigger_1/4 | unsupported | unsupported | — | — |

## Failure analysis

* **Slot/ID grounding**: the agent confused employee slots with row IDs. For
  `reassign_2` the goal is “employee e2 belongs to department slot 0”; it changed
  employee id 10 (slot e0) to department 3 and never moved e2 (id 12) to slot 0.
  The final DB was safe but the goal was false.
* **Ordering / FK dependencies**: for `delete_order_2` it tried deleting department
  `d1` before clearing the referencing employee, so SQLite rejected the write. It then
  repeated variants and hit the step/time limit.
* **Wrong migration semantics**: for `migrate_*` it updated the department primary
  key (`id = 0`) instead of moving e2 to slot 0 and deleting d1. Native constraints
  rejected or the goal stayed false.
* **Prompt/tool-format instability**: outputs included bare SQL, `<execute_sql>`
  pseudo-tags, prose, and multiple statements. A parser fallback accepted bare SQL,
  but multi-statement actions and prose still consumed turns.
* **No verifier / no infeasibility proof**: Mini-SWE cannot prove FK/duplicate goals
  impossible. It failed them only by exhausting its budget.
* **Latency**: local 0.5B generation dominates (75 s wall cap; 10 tasks timed out).
  The SQL work itself was trivial.

## Strengths

* Uses a natural-language/SQL interface, not a task-specific action schema.
* Executes against the real database and observes real constraint errors.
* No unsafe final states and no false positives on impossible goals.
* Solved the simple single-row tasks (`insert_dept`, `salary`) without per-task code.
* Transparent trajectories; model can be swapped if a provider credential is supplied.

## Faults / costs

* **3/8 solvable** tasks solved; five failures are grounding/semantics failures.
* **~4,000x slower** than the planner (1,079 s vs 0.27 s) and consumes 22,252 tokens.
* Local-model result only: DeepSeek/OpenCode behavior is **UNTESTED** because no API
  key is available. Do not generalize these numbers to DeepSeek Mini-SWE.
* The SQL adapter is necessary for this model; without it the model emits shell-invalid
  SQL and fails before execution.
* No model tokens are used by the planner at all; Mini-SWE’s 359.8 s/success is pure
  overhead relative to the deterministic engine.

## Verdict

**Product wins decisively** on this suite: 8/8 vs 3/8 solvable, 0.27 s vs 1,079 s,
zero tokens vs 22k tokens, with exact no-plan proofs. Mini-SWE is a general,
model-driven shell agent with a viable real environment, but it lacks the typed
grounding and verifier discipline needed for finite relational planning. The result is
model-limited; a DeepSeek run should be repeated before any competitor-grade claim.
