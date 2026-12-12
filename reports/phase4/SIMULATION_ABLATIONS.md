# Simulation Ablations

## Measured in this phase

### Planner vs real snapshot search (Phase 4 suite)

| Metric | Planner | Snapshot |
|---|---:|---:|
| Solved | 21/30 | 21/30 |
| SQLite solved | 8/15 | 8/15 |
| Git solved | 13/15 | 13/15 |
| SQLite exploratory ops | **12** | **23,227** |
| Git exploratory ops | **22** | **1,539** |
| Total native ops | **34** | 24,766 |
| Snapshots | 319 | 24,794 |
| Wall | **10.7 s** | 49.7 s |
| Model tokens | 0 | 0 |

After repairing the Git worktree-preservation adapter, snapshot search matches the
planner's success on all 21 solvable tasks. Simulation reduces real exploratory
operations ~1,900x on SQLite and ~70x on Git, ~728x overall.

### Fast Downward on encodable Git subset (8 tasks)

| Metric | Planner | Fast Downward |
|---|---:|---:|
| Solved | 8/8 | 8/8 |
| Plan length | 1-2 | 1-2 (identical) |
| Native ops | 14 | 14 |
| Wall | ~2.9 s (subset share, estimated) | 20.6 s |

Both find identical minimal plans. Fast Downward is slower end-to-end here because of
per-task translator/driver startup; small state spaces give heuristics little to do.
Five merge tasks and two protected/impossible tasks were not encoded.

### Verifier on/off (Phase 3 fixed adapter, 20 dev tasks)

| Metric | DeepSeek native | DeepSeek verifier |
|---|---:|---:|
| Solved | **16** | 15 |
| Native ops | 40 | **29** |
| Prompt tokens | 10,992 | 10,171 |
| Completion/reasoning tokens | 34,832 / 34,452 | 34,427 / 34,125 |
| List cost | $0.0224 | $0.0221 |
| Wall | 826 s | 1,004 s |
| Invalid outputs | 6 | 0 |

Verification reduces native operations but not success; it adds wall time and one safe
abstention. Some provider empty-content failures remain.

### Interface repair

Invalid outputs 17 -> 6 native, 17 -> 0 verifier on 19 tasks; success unchanged. This is
an interface gain, not simulation intelligence.

### Counterfactual comparison

5 sealed tasks, 6 candidates: mean 3.4 valid alternatives, 0 unsafe-now. No integrated
selection policy, so no decision-benefit claim.

## Tested in this phase

CP-SAT ties the planner on SQLite correctness/ops (8/8 + 5 infeasible, 12 ops) but is
5.2x slower end-to-end (1.39 s vs 0.27 s). Mini-SWE with local Qwen0.5B solves only
3/8 solvable SQLite tasks (45 calls, 22,252 tokens, 1,079 s) and makes no unsafe write;
its failures are slot/ID grounding and FK ordering.

## Not run

Adaptive router, LLM goal translation, cross-system planner, advisor, DeepSeek/OpenCode
Mini-SWE, SQLite PDDL, Git merge/protected PDDL, and CP-SAT on Git. All are UNTESTED.

## Conclusion

Keep the deterministic planner and verifier; the snapshot comparison supports the
simulation advantage on both SQLite and Git after the adapter fix. CP-SAT ties on
correctness but loses efficiency at this scale; Mini-SWE is far less reliable. Remove
nothing from the core. Do not add adaptive or counterfactual orchestration until it
beats the plain planner.

### CP-SAT on SQLite (13 tasks)

| Metric | Planner | CP-SAT |
|---|---:|---:|
| Solvable solved | 8/8 | 8/8 |
| Infeasible proved | 5/5 | 5/5 |
| Native ops | 12 | 12 |
| Build + solve | 0.27 s | 1.39 s |

Tie on correctness and plan length; planner 5.2x faster end-to-end.

### Mini-SWE-Agent on SQLite (13 tasks, local Qwen0.5B)

| Metric | Planner | Mini-SWE |
|---|---:|---:|
| Solvable solved | 8/8 | 3/8 |
| Unsupported | 2 | 2 |
| Calls | 12 native ops | 45 model calls |
| Tokens | 0 | 22,252 |
| Wall | 0.27 s | 1,079 s |
| Unsafe | 0 | 0 |

Mini-SWE failures are slot/ID grounding, FK ordering, and migration semantics. DeepSeek
Mini-SWE was not run because no API credential is present.
