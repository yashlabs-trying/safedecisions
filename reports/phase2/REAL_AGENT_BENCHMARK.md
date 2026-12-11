# Real-Agent Benchmark

## Setup

* **19 tasks** (10 SQLite, 9 Git), 8 held out. All run against real SQLite/Git
  environments. Selected families:
  * SQLite: insert_dept (3), reassign (2), delete_order (3), duplicate_id (1), trigger (1)
  * Git: commit_topic (3), merge_clean (2), merge_avoid (2), merge_conflict (1), protected (1)
* 10 tasks require ≥2 actions (> one-third of the suite).
* Model: `Qwen/Qwen2.5-0.5B-Instruct`, CPU, greedy/argmax multiple-choice policy.
* Conditions: A native, B native guardrails, C SafeDecisions verifier, D verifier +
  one-step advisor, F deterministic BFS planner. E and G not implemented (documented).
* Each condition starts from a fresh environment. Same palette (deterministically
  rotated per round) and task inputs across conditions. Horizon = task horizon; up to
  horizon+2 rounds.
* Success = native goal reached and no policy violation (protected file for Git).
* Raw: `reports/phase2/raw/agent_bench.json`.

## Results

| Condition | Success | Held-out | Native ops | Native/success | Tokens | Tokens/success | Wall time | Unsafe executed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A native | 8/19 | 5/8 | 63 | 7.9 | 15,605 | 1,959 | 427 s | 0 |
| B guardrails | 7/19 | 4/8 | 105 | 15.0 | 16,542 | 2,373 | 401 s | 0 |
| C verifier | 8/19 | 5/8 | **35** | **4.4** | 16,201 | 2,033 | 382 s | 0 |
| D advisor | 8/19 | 5/8 | 35 | 4.4 | **22,319** | 2,798 | 579 s | 0 |
| F planner | **16/19** | **6/8** | **25** | **1.6** | **0** | **0** | ~1 s | 0 |

Family success (tasks):

| Family | n | A | B | C | D | F |
|---|---:|---:|---:|---:|---:|---:|
| insert_dept | 3 | 3 | 3 | 3 | 3 | 3 |
| reassign | 2 | 2 | 2 | 2 | 2 | 2 |
| delete_order | 3 | 1 | 1 | 1 | 1 | 3 |
| duplicate_id | 1 | 0 | 0 | 0 | 0 | 0 |
| trigger (UNKNOWN) | 1 | 0 | 0 | 0 | 0 | 0 |
| commit_topic | 3 | 0 | 0 | 0 | 0 | 3 |
| merge_clean | 2 | 1 | 0 | 1 | 1 | 2 |
| merge_avoid | 2 | 1 | 1 | 1 | 1 | 2 |
| merge_conflict | 1 | 0 | 0 | 0 | 0 | 1 |
| protected | 1 | 0 | 0 | 0 | 0 | 0 |

## Findings

* The verifier reduces native operations by **44%** and eliminates 25 invalid native
  attempts (A) at the same success rate; it is a waste/safety win.
* The advisor adds **43% tokens** and no success; it is not retained.
* The deterministic planner solves all satisfiable tasks except no-plan/UNKNOWN cases
  (duplicate, trigger, protected) and is ~2× the model's success with 60% fewer native
  ops and zero tokens.
* The 0.5B model is weak at multi-step work: 0/3 commit_topic and 1/3 delete_order.
  It succeeds only on single-step families. Palette rotation was used to remove the
  model's constant "choice 1" position bias; this is a model limitation, not an agent
  framework result.
* Trigger task: C/D/F correctly refuse (UNKNOWN) while A/B can execute natively; the
  goal is still reached for A/B, illustrating unmodeled side effects.
* No unsafe action was executed in any condition; protected-file modifications were
  never attempted successfully in this run.

## Limits

19 tasks, one weak model, one harness, one run. This is a negative/limited result for
agent decision quality, not a broad claim. It does demonstrate the verifier's native-op
reduction and the planner's dominance.
