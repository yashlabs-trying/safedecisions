# Sealed Benchmark Results

## Suite

30 sealed tasks built from **unused executable configurations** (15 SQLite, 15 Git),
manifest frozen before model comparison: `reports/phase3/raw/sealed_manifest.json`.

The requested 5-per-category split (dependency/Git/database/resource/drift/recovery) is
**not fully realized**: the suite reuses SQLite/Git families and does not add new
resource or drift generators. This is a scope limitation.

## Condition E — deterministic native search (all 30)

| Metric | Value |
|---|---:|
| Solved | **22/30** |
| Solved / solvable | **22/22** |
| No-plan (independently proven) | 6 |
| UNKNOWN (unsupported trigger) | 2 |
| Native operations | 34 |
| Expanded states | 305 |
| Candidates generated | 11,904 |
| Model tokens | **0** |
| Wall time (all 30, incl. compile/plan) | ~20 s |

Failures: duplicate id (2), FK contradiction (2), protected policy (2), trigger (2).
No solvable task was missed.

## DeepSeek conditions on sealed subset (10/30)

Only the first 10 sealed tasks (SQLite) were run because API latency was ~28 min per
10 tasks, exceeding the budget.

| Metric | Native | Verifier |
|---|---:|---:|
| Observed solved | **5/10** | **5/10** |
| Native ops | 19 | 9 |
| API calls | 19 | 14 |
| Prompt/completion tokens | 4,889 / 31,427 | 3,807 / 18,637 |
| Reasoning tokens | 31,229 | 18,510 |
| List cost | $0.0196 | $0.0117 |
| Wall time | 910 s | 771 s |
| Invalid outputs | 7 | 0 |
| Verifier rejections | 0 | 5 |
| API empty-content failures | **4 tasks** | **4 tasks** |

**Critical caveat:** 4 of the 5 failures in each model condition were **provider
empty-content failures after retries**, not model decisions. The observed 5/10 is a
lower bound under an unstable response path, not a clean model score.

## Native search on the same 10 tasks

* 6/10 solved (all solvable; 4 no-plan)
* 7 native operations
* 0 model tokens
* <1 s

Native search wins the one solvable task DeepSeek missed (`delete_order_4`) and loses
none. It uses far fewer native operations.

## Not run

Conditions C (advisor), D (hybrid planner), and F (adaptive) were not run. No Qwen
sealed results exist. No 30-task sealed model comparison was completed. These gaps are
reported rather than filled with inferred results.
