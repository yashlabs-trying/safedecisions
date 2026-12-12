# Performance and Cost

## Phase 4 deterministic track

| Metric | Planner A | Snapshot E |
|---|---:|---:|
| Tasks | 30 | 30 |
| Solved | 21 | 13 |
| Native operations | **34** | 26,718 |
| Search expansions/snapshots | 319 | 26,746 |
| Wall | **10.7 s** | 181.2 s |
| Model tokens | **0** | 0 |
| API cost | **$0** | $0 |
| Unsafe execution | 0 | 0 |
| False SAFE | 0 | 0 |

The planner includes compile + BFS + native execution. Snapshot includes real clone/
backup and native operations. SQLite snapshot disk was not fully instrumented; the
sum of successful snapshot sizes was ~0.27 MB, not total write volume.

## Competitor footprint

| Project | Build/install | Notes |
|---|---|---|
| Fast Downward | built release, ~179 MB binary | no PDDL task encoder |
| OR-Tools | `ortools 9.15.6755`, CP-SAT smoke OPTIMAL | no task encoder |
| Mini-SWE-Agent | source inspected | no adapter / not installed |

## Model track (prior Phase 3 fixed baseline)

DeepSeek Flash 20 dev tasks: native 16/20, verifier 15/20; ~45k tokens, ~$0.022
list cost, $0 cash under Go allowance; API errors remain a confound. No Phase 4 API
spend occurred.

## Cost per verified success

* Planner: $0 model cost, ~0.36 s/task wall, 1.6 native ops/success overall.
* Snapshot: $0 model cost, ~6 s/task wall, ~890 native ops/success (dominated by Git
  adapter failures; SQLite uses ~1,936 ops/success vs planner ~1.5).
* Fast Downward/OR-Tools/Mini-SWE: UNTESTED.

## Resource limits

Planner and snapshot ran locally on CPU; no GPU, no rented infrastructure, no new
mandatory dependency in the Rust core. Phase 4 API spend: **$0**.
