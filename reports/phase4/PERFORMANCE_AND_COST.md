# Performance and Cost

## Phase 4 deterministic/competitor track

| Condition | Tasks | Solved | Native ops / calls | Wall | Tokens | Cost |
|---|---:|---:|---:|---:|---:|---:|
| Product planner (all) | 30 | **21** | **34 ops** | **10.7 s** | 0 | $0 |
| Product planner (SQLite) | 15 | **8/8 solvable** | **12 ops** | **0.27 s** | 0 | $0 |
| Snapshot search | 30 | **21** | 24,766 ops | 49.7 s | 0 | $0 |
| Fast Downward (8 Git) | 8 | **8** | 14 ops | 20.6 s | 0 | $0 |
| CP-SAT (13 SQLite) | 13 | **8/8; 5 proved infeasible** | 12 ops | 1.39 s | 0 | $0 |
| Mini-SWE local Qwen0.5B | 13 | **3/8 solvable** | 45 calls | 1,079 s | 22,252 | $0 local |

The planner includes compile + BFS + native execution. CP-SAT wall includes model
construction (0.62 s) + solve (0.77 s); it is 5.2x slower than the planner on the same
SQLite subset. Mini-SWE wall is dominated by local CPU generation, not SQL execution.

## Competitor footprint

| Project | Build/install | Notes |
|---|---|---|
| Fast Downward | release build, ~179 MB | PDDL comparison on 8 Git tasks |
| OR-Tools | `ortools 9.15.6755` | CP-SAT SQLite encoder; 8/8 + 5 infeasible |
| Mini-SWE-Agent | package `2.4.6`, local Qwen0.5B | real agent loop; 3/8 solvable |

## Model track (prior Phase 3 fixed baseline)

DeepSeek Flash 20 dev tasks: native 16/20, verifier 15/20; ~45k tokens, ~$0.022
list cost, $0 cash under Go allowance; API errors remain a confound. No Phase 4 API
spend occurred.

## Cost per verified success

* Product planner: $0 model cost, ~0.36 s/task wall (all 30), 1.6 native ops/success.
* CP-SAT: $0 model cost, 1.39 s total / ~0.11 s per task model+solve, 1.5 native ops/success.
* Fast Downward: $0 model cost, ~2.6 s/task including driver, 1.75 ops/success.
* Mini-SWE local: $0 API cost, **359.8 s/success**, **7,417 tokens/success**,
  15 model calls/success. DeepSeek Mini-SWE not run.

## Resource limits

All runs on local CPU; no GPU, no rented infrastructure, no new mandatory dependency in
the Rust core. Phase 4 API spend: **$0**. Mini-SWE local model loaded from Hugging Face
and ran CPU-only.
