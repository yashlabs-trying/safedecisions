# Performance and Cost

## Phase 4 deterministic track

| Metric | Planner A | Snapshot E |
|---|---:|---:|
| Tasks | 30 | 30 |
| Solved | **21** | **21** |
| Native operations | **34** | 24,766 |
| Search expansions/snapshots | 319 | 24,794 |
| Wall | **10.7 s** | 49.7 s |
| Model tokens | **0** | 0 |
| API cost | **$0** | $0 |
| Unsafe execution | 0 | 0 |
| False SAFE | 0 | 0 |

The planner includes compile + BFS + native execution. Snapshot includes real clone/
backup and native operations. Successful snapshot disk sizes sum to ~470 KB; total
write volume was not instrumented.

## Competitor footprint

| Project | Build/install | Notes |
|---|---|---|
| Fast Downward | built release, ~179 MB binary | PDDL comparison on 8 Git tasks: tie 8/8, 14 ops, 20.6 s |
| OR-Tools | `ortools 9.15.6755`, CP-SAT smoke OPTIMAL | no task encoder |
| Mini-SWE-Agent | source inspected | no adapter / not installed |

## Model track (prior Phase 3 fixed baseline)

DeepSeek Flash 20 dev tasks: native 16/20, verifier 15/20; ~45k tokens, ~$0.022
list cost, $0 cash under Go allowance; API errors remain a confound. No Phase 4 API
spend occurred.

## Cost per verified success

* Planner: $0 model cost, ~0.36 s/task wall, ~1.6 native ops/success overall.
* Snapshot: $0 model cost, ~1.7 s/task wall, ~1,179 native ops/success.
* Fast Downward: 8/8 supported Git tasks, 14 native ops, ~2.6 s/task including driver.
* OR-Tools/Mini-SWE: UNTESTED on tasks.

## Resource limits

Planner and snapshot ran locally on CPU; no GPU, no rented infrastructure, no new
mandatory dependency in the Rust core. Phase 4 API spend: **$0**.
