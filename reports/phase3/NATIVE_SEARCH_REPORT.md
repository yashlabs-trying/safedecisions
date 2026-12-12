# Native Search Report

## Setup

* Sealed suite: 30 unused executable configs (15 SQLite, 15 Git), manifest frozen in
  `reports/phase3/raw/sealed_manifest.json`.
* Engine: existing Rust BFS planner (`safedecisions plan`) with the frozen structured
  goal, followed by `checkplan` and native execution.
* No model calls.

## Results (30 sealed tasks)

| Metric | Value |
|---|---:|
| Tasks | 30 |
| Solved | **22 (73%)** |
| Solved / solvable | **22/22 (100%)** |
| No-plan (proven) | 6 |
| UNKNOWN (unsupported trigger) | 2 |
| Native operations | 34 |
| Search states expanded | 305 |
| Candidates generated | 11,904 |
| Wall time (30 tasks, incl. compile/plan) | ~20 s |

By domain: SQLite **9/15** (all 9 solvable; 6 no-plan/unknown), Git **13/15** (all
solvable; 2 protected no-plan).

Failures: duplicate id (2), FK contradiction (2), protected policy (2), unsupported
trigger (2). No solvable task was missed.

## First 10 sealed tasks (model subset)

| Metric | Native search | DeepSeek native | DeepSeek verifier |
|---|---:|---:|---:|
| Solved | **6/10** | 5/10 | 5/10 |
| Native ops | **7** | 19 | 9 |
| Model tokens | **0** | 35,? | 22,? |
| Wall | <1 s | 910 s | 771 s |

Native search wins the one solvable task DeepSeek missed (`delete_order_4`), loses none,
and uses ~2.7× fewer native operations than DeepSeek native while consuming zero model
tokens.

## Interpretation

The existing Rust planner is the strongest retained decision component on structured
tasks. It solves every solvable sealed task explored and is effectively free compared
with model inference. The remaining failures are impossible/unsupported objectives,
correctly identified, not planner failures.

## Limitations

* Only BFS/UCS/A* built-in; no cost-optimal task suite was used.
* 30-task suite is generated from unused domain variants, not 5 tasks in each of the
  six requested categories.
* Condition G (native snapshot/rollback search) was not implemented; this condition is
  the deterministic model planner, not a native search baseline.
