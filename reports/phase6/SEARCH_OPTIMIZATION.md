# Search Optimization

## Change

Added a schema-gated native assignment path in `src/assign.rs` and dispatched it from
`cmd_plan` before general search. All other tasks fall back to the unchanged Rust
planner.

The path:

1. recognizes `assigned`/`used` variables and `assign_wN_sM` actions;
2. builds allowed pairs and dependency edges from the spec;
3. runs bipartite matching;
4. emits actions in dependency order;
5. returns `infeasible` when no matching exists;
6. leaves validation to the existing `checkplan` path.

## Measured effect

| Metric | Old A* | New native |
|---|---:|---:|
| Feasible solved | 11/33 | **33/33** |
| Infeasible classified | 0/9 proved | **9/9** |
| Expanded states | 1,059,094 | **0** |
| Generated successors | 23,710,202 | **0** |
| Total wall | 296.6 s | **0.715 s** |
| Median task latency | ~10.0 s | ~0.013 s |
| Dynamic replan | 1/8 | **8/8** |

## Not changed

No incremental state representation, heuristic, landmark, partial-order, or symmetry
machinery was added. The measured bottleneck was eliminated by structural classification
and matching; additional machinery would not address the failure.

## Fallback

Non-assignment specs (Phase 3/4 SQLite/Git) still use the general planner. Phase 4
regression: 21/30 solved, 34 ops; Phase 3: 22/30 solved, 34 ops.
