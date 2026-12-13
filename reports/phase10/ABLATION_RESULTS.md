# What each measurement isolates

Unless otherwise stated, numbers are medians. A0 and A11 are actual binaries, not a product of individual speedups. The intermediate kernel is a bundle. Unmeasured per-feature CPU and RSS, allocations and other unreported cells are UNTESTED. No new runtime dependency in any row. Source deltas are physical lines against c721339, shared files counted once. See raw/final/metrics.json for sample counts, ranges and nearest-rank p95 when n ≥ 20.

| ID | Experiment and result | Cost and scope |
|---|---|---|
| A0 | Frozen Phase 9, eight aggregate comparison failures | Dense 500 CLI 1233 ms, CPU 1180 ms, RSS 335148 KiB, 109 MB |
| A1 | 938946e passed the four original new tests | compile.rs +26/−68. Standalone performance UNTESTED |
| A2 | Same final binary, verbose vs compact dense 500, identical witness | 1738 → 40 ms, RSS 335136 → 3568 KiB, 3858 B compact. CPU 1670 ms → below timer resolution. compact.rs +147, main +18, assign +3/−3 |
| A3 | Recompile vs reuse health plan with verification | 113.52 → 15.75 µs, session.rs +174, optional trajectory +120 |
| A4 | Mixed 100k one change, Phase 9 → intermediate → final | 346 → 68 → 8 µs, one affected object. exec.rs +16/−22 including scratch reuse |
| A5 | Ordered overflow guard and correct IDs in A1, no separate faster reduction | Sum 100k 37.67 → 5.10 µs combined, 10k regressed. Changes shared with A1 |
| A6 | Existing adaptive versus fixed incremental, no replacement | 100k sparse local 8.10 vs 8.40 µs. Invariant full reference 4526 vs adaptive 5339 µs |
| A7 | Isolated width sweep in chunks.csv and full rerun | 100k one write about 35 → 4.5 µs with up to 8× first-write payload. state.rs +8/−1 |
| A8 | Boolean UCS vs original, same cost 5 | 805 → 5 expansions, 12075 → 25 checks. search.rs +55/−1. Rollout repair verify.rs +35/−10 |
| A9 | Held-out service 10 → 15 → 20 correct of 20 | Observation 19.60 ms. 182 Python experiment lines, no promotion |
| A10 | Direct bypass vs physical exploration, cold | 219 → 154 real operations. Total lifecycle 32.37 → 24.60 s, CPU 23.90 → 20.42 s. Benchmark policy only |
| A11 | Final binary, 62 tests, five tracks | Dense lifecycle 57.39 ms, sparse 232.54 ms. Kernel sweep 84 CPU seconds and 301468 KiB peak. See scorecard |

The production Rust change totals +485/−105 including three export lines. Python worker unchanged. The scripts and examples are separate from the default installation. No second planning framework, general relevance cache, learned controller, incremental real reduction, persistent process or automatic semantic updater. An in-process assignment call reuses validated rows while rechecking every solution. The old Graph IR path is still needed for general domains. No isolation claim for the interaction between chunk size, expression scratch and compiler layout. Full factorial benchmarking, a separate budget for every allocator and per-stage compact validation timing remain open.
