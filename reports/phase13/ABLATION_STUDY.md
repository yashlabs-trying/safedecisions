# Frozen ablation matrix

All counts below use the same 546 eligible requests. The additional 42 unsupported requests abstained under every arm. Calls count physical invocations. Steps count attempted increments including a terminal refusal. Wall and CPU include setup and first-use confirmation in milliseconds. Parent peak RSS was 23,944 KiB in every arm, a shared high-water mark that cannot resolve small allocations.

| Arm | First correct / attempted | Verified | False | Calls | Steps | Wall | CPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frozen increment |297/546|0|n/a|0|0|9|9|
| Refresh only |428/546|0|n/a|0|0|26|25|
| Phase 12 |516/546|546|0|850|1084|4927|5035|
| No reuse |521/546|546|0|948|948|5218|5354|
| Include irrelevant tag |521/546|546|0|935|935|5225|5239|
| No composition |521/546|546|0|588|822|3525|3508|
| Sequential selection |525/546|546|0|490|490|2914|2993|
| No zero-gain stop |485/485|546|0|589|589|3044|3099|
| No belief correction |428/546|546|0|672|672|3051|3078|
| Demand only |428/546|546|0|423|423|2151|2210|
| Full |521/546|546|0|458|458|2495|2574|

For each verifying arm coverage is 546/546 eligible (95% Wilson 99.30–100%) and false VERIFIED 0/546 (0–0.70%). The no-stop first rate has interval 99.21–100% on 485 attempts and 61 abstentions. No-update prevents candidate elimination so stopping cannot converge. No-compose reads multi-step paths directly. No-reuse still permits belief updates. Phase 12 uses one full trajectory per confirmation. Counts and timing differences include those interactions. All ablations reuse the 154-line engine with flags, or the unchanged Phase 12 learner and the common evaluator. No additional solver or production code. No separate binary memory isolation across arms.

Retain scoped evidence, composition and updates. Ranking and stopping improve acquisition cost with a precision tradeoff. Skip discovery for pure confirmation. No neural proposal path was added. The archived Phase 12 symbolic control is the only comparison for neural proposals. The new Qwen agent is a downstream consumer. Per-arm intervals, setup costs and warm timings are in [summary](raw/summary.json).
