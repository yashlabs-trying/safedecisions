# Phase 11 engineering verdict

**CONDITIONAL GO for controlled, model-only simulation. No Phase 12 authorization.** The implementation is materially faster on the demonstrated workloads. The short CPU stress runs establish episode count and replay consistency. Longer operation on broader domains, dynamic schema changes, hard process-tree resource containment and actual RL training remain unqualified.

| Area | Judgment | Measured basis |
|---|---|---|
| Speed | GO for localized quantified work | Random 100k median 3676 → 8.20 µs, one immediate duplicate in 200 calls |
| Memory | CONDITIONAL GO | No read-only fork heap allocation. Changed branches grew 40 B. Profile peak grew 440 KiB. |
| CPU cost | GO for tested stream | Single-worker CPU 17.32 → 2.99 s per million episodes |
| Transition accuracy | GO in scope | All 1299 permitted effects matched, 10,000 historical assignment checks without disagreement |
| Verification | GO in scope | 68 Rust tests, 4,000 randomized branch decisions and periodic independent full replay |
| Branching | GO for read-heavy forks | 6262 → 60 ns. First mutation 6615 → 7353 ns. |
| Scalability | CONDITIONAL GO | 100k compiled objects and one million raw slots. No million-object domain claim. |
| Reliability | CONDITIONAL GO | One million episodes in each worker configuration, deterministic digests. No long-duration final soak. |
| Maintainability | GO | Four production Rust files changed, net +130 lines including collision test. No new dependency. |
| RL readiness | CONDITIONAL GO | Bounded replay-checked batch evidence. No training or Prime integration test. |

## Decision boundaries

The strongest result is the 5.56× single-worker episode throughput improvement with identical seeds and independent periodic replay. Two workers improved 6.96× over their paired Phase 10 run. A cache hit is a reused prediction. No claim of additional independent experience or model quality follows.

The final real replay recorded 180 rejected operations. Bypassing rejection deliberately changed 36 disposable Git fixtures, matching the baseline. No labeled false SAFE or false UNSAFE occurred. Users must honor the verdict. Search retained five expansions on the original solvable distractor task versus 805 on the older control. Both the baseline and final historical assignment checks rejected 165 mutations and 165 deletion controls. No observed divergence justifies weakening verification.

Use replay only when identical parent/action pairs recur. The same representation can regress in deep, low-reuse sessions. Whole-state materialization, verbose external input, dynamic schema mutation and large private writes remain expensive or unsupported. The failed slice experiment is excluded from the engine. The sparse encoder is a Python helper for bounded inputs and preserves the existing Rust validator.

## Evidence map

* [Baseline reproduction and ranked costs](BASELINE.md) and [paired performance](PERFORMANCE.md)
* [Execution and invalidation](ARCHITECTURE.md) and [differential evidence](CORRECTNESS.md)
* [Branching and memory](MEMORY_AND_BRANCHING.md) and [cache ablations](CACHE_AND_ABLATIONS.md)
* [Sustained CPU and cost](RELIABILITY_AND_COST.md) and [rollout readiness](RL_READINESS.md)
* [Reproduction commands](REPRODUCE.md), [machine-readable results](raw/summary.json) and [manifest](SHA256SUMS)

Base 27c6ad8. Engine and benchmark work through 866f390. The evidence commit adds these reports and raw measurements. No release, push, GPU use, training, automated rule changes or next-phase work.
