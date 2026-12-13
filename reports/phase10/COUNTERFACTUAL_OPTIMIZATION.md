# Track C

src/search.rs relevant builds a temporary map of writers and walks backward from the goal through guards and permissions. The restriction applies only to UCS, Boolean slots, constant Boolean writes, total supported Boolean formulas, finite small nonnegative costs and no rules, invariants, bounds, rewards, unmodeled operations or terminations. All other cases retain the full scan. Every writer of a relevant variable remains. Deleting an excluded step preserves the projection and cannot increase depth or cost. Each kept action still passes its original permission and applicability checks. The general action-list API and exhaustive verification retain all actions. This is a search-specific candidate set, with no claim that excluded actions are invalid. No heuristic symmetry, commutation, branch-and-bound or pruning of unknown failures.

scripts/phase10_search.py uses an independent bit-mask UCS oracle over the same finite positive-cost task, with multiple orders, a costly shortcut and a possible unreachable target. Horizon covers every monotone change. Raw final/search.jsonl alternates binaries for five repeats each at 0, 5 and 10 unrelated actions. All returned costs and infeasible outcomes matched. Tests also require permissions to enter the closure and invariants to force fallback.

| Ten unrelated actions | Phase 9 | Phase 10 |
|---|---:|---:|
| Solvable minimum cost |5|5|
| Expansions |805|5|
| Candidate checks |12075|25|
| Simulated transitions |7705|10|
| Cold CLI median ms |52.42|38.01|
| Impossible expansions |12288|1|
| Impossible checks |184320|0|
| Impossible transitions |82944|0|
| Impossible cold CLI ms |207.34|45.18|

Checks are derived as expanded states times the fixed candidate count. They exclude repeated guards inside stepping. The solvable case saves 7,695 transitions and 12,050 candidate checks. The impossible case has no writer of the goal. The reduction is specific to separable workloads. No general estimate of expansions saved in engineering or proof of arbitrary A* admissibility.

## Shared prefix

examples/reuse.rs evaluates 64 suffixes after 32 shared increments. All outcomes are compared with full recomputation and the chosen 33-cost path is verified. Ten alternating samples in raw/final/reuse.jsonl. Independent restarts used 2,112 steps per set, median 1,175.49 µs. Forking from one prefix used 96 steps, median 127.39 µs. This saves 2,016 transitions and raises evaluated alternatives from about 54,400 to 502,400 per second. Timing excludes the independent replay. No rounding of return values into training targets. Raw compare scores refer to bounded prefix rewards, independent of the minimum-cost solver.

No suffix cache crosses a state change. Existing local and full repair run in raw/final/recovery.jsonl with final-state verification. No automatic preference for localized repair is justified by the prior results.
