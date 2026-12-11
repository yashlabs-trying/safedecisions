# Experiment Design

## Question

Does a stronger model (DeepSeek V4.1 Flash) understand and use SafeDecisions
simulation better than the original Qwen2.5-0.5B, and does simulation improve
strong-model task success, safety, or cost?

## Conditions (this resumed experiment)

| ID | Condition | Model | Simulation |
|---|---|---|---|
| A | Qwen native | Qwen2.5-0.5B-Instruct | no |
| B | Qwen + simulation | Qwen2.5-0.5B-Instruct | verifier |
| C | DeepSeek native | deepseek-v4.1-flash | no |
| D | DeepSeek + simulation | deepseek-v4.1-flash | verifier |

Conditions E (hybrid planner), F (deterministic planner), and G (native search) from
the larger proposal were **not run** in this resumed four-condition scope. Existing
Phase 2 F/G-equivalent observations are referenced, not re-labeled as new results.

## Tasks

* 19 tasks from the frozen Phase 2 executable suite (10 SQLite, 9 Git).
* 1 added held-out Git task (`git_commit_topic_4`) to reach 20.
* The added task was frozen before observing DeepSeek results and was run on both
  models under the same interface; Qwen results were regenerated for it locally.
* All tasks use real disposable SQLite/Git environments and independent native goal
  checks.
* Task-level details: `TASK_SPECIFICATIONS.md`.

## Interface

Both models receive the same numbered action palette and emit an action index
(frozen Phase 2 interface). This is a controlled model comparison, not a new
free-form-agent design. The model is told to output only the action number. The
palette is deterministically rotated per round.

## Budgets / controls

* Same tasks, initial environments, palettes, horizons, and verifiers across models.
* Max rounds = task horizon + 2.
* DeepSeek temperature 0, thinking mode on, `max_tokens=2048`.
* No discovered plans shared across conditions; each run starts fresh.
* Qwen extra task re-run with the same harness and local model; the model cache was
  removed afterward.
* API cost tracked from provider `usage.opencode.list_cost` and allowance.

## Metrics

Success, unsafe execution, native operations, invalid actions, verifier rejections,
prompt/completion/reasoning tokens, wall time, list-equivalent cost, held-out success,
paired wins/losses/ties, and failure root cause.

## Frozen evidence

* `reports/deepseek/raw/deepseek_agent.json` (19 tasks, DeepSeek A/D)
* `reports/deepseek/raw/deepseek_extra20.json` (20th task, DeepSeek)
* `reports/deepseek/raw/qwen_extra20.json` (20th task, Qwen)
* `reports/phase2/raw/agent_bench.json` (frozen Qwen 19-task suite)
* `reports/deepseek/raw/deepseek_metrics.json` (paired analysis)
