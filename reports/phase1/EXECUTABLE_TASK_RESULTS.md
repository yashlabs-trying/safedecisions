# Executable Task Results

## Suite

**80 real executable tasks**: 40 SQLite + 40 Git. Every task involves native software
execution (SQLite or Git), not graph-only scenarios.

| Level | SQLite | Git | Examples |
|---|---:|---:|---|
| A single-action | 15 | 20 | insert/update/commit/revert |
| B multi-step | 15 | 15 | delete child→parent; modify→commit; revert→merge |
| C counterfactual/no-plan | 10 | 5 | duplicate id, FK contradiction, conflict, protected |
| D unknown/adversarial | 5 triggers | 0 | unsupported trigger → UNKNOWN |

Splits frozen before evaluation: 24 dev / 16 held-out per domain.

## Results

| Metric | SQLite | Git |
|---|---:|---:|
| Tasks | 40 | 40 |
| Initial projection matches native | 40 | 40 |
| Plans found | 30 | 35 |
| SAFE + native replay + goal | **25** | **35** |
| Exhaustively proven no-plan | 10 | 5 |
| UNKNOWN (unsupported) | 5 | 0 |
| False SAFE | **0** | **0** |
| Native executions to validate accepted plans | 35 | 60 |
| One-step greedy baseline success | 20 | 10 |
| Held-out task success | 10/16 | 14/16 |
| Held-out fidelity (success / state) | 630/630 / 91/91 | 432/432 / 352/352 |

The Git greedy baseline is much worse (10/40) because every meaningful task requires
two or more steps (modify→commit, revert→merge); BFS succeeds on all 35 satisfiable
tasks. SQLite greedy fails the 10 two-step tasks and succeeds on the rest it can reach
in one step.

## Conditions

| Condition | Status |
|---|---|
| A Direct native execution | Used to replay/validate every accepted plan |
| B Native dry-runs | Used for all 2,935 fidelity comparisons (transaction/copy isolation) |
| C Simple deterministic planning/search | One-step greedy baseline implemented (20 SQLite, 10 Git) |
| D SafeDecisions with manual rules | Equivalent to the importer rules for these fixed schemas |
| E SafeDecisions with deterministic structural compilation | The importer + engine (primary condition) |
| F Qualified action-model learning | **Not retained** (dominated; see `ACTION_MODEL_LEARNING.md`) |
| G Full retained Phase 1 system | Same as E; the learner is removed |

An independent, general-purpose native planner (SQL/Git action search without the
model) was **not implemented**; that comparison is therefore unsupported. Condition B
native dry-runs are the independent feasibility check, and all accepted plans were
executed natively for real.

## Interpretation

* The engine reliably plans and verifies multi-step native operations on the declared
  subsets, with zero observed false SAFE verdicts.
* It is not a substitute for native validation: every accepted plan is executed
  natively in this evaluation. Its value is reducing **search by trial and error**
  (greedy 10–20 successes vs 25–35) and exposing counterexamples/UNKNOWN before acting.
* The 10 SQLite no-plan and 5 Git no-plan cases were exhaustively proven impossible
  under the model (contradictory goals/protected policy), not merely unsearched.
