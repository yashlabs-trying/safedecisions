# Measured cost and break-even

All measurements are local on an i5-1155G7 under WSL2. No API or hardware rental charges. Energy, labor and depreciation were not priced. The [whole agent job](raw/agent.time) took 1,352.65 seconds, 5,095.22 CPU seconds and peak RSS 1,891,544 KiB. The five-call pilot was separate. The 504 trial timers sum to 1,320.83 seconds. The remaining 31.82 seconds include staging, checks, server initialization, logging and shutdown. They cannot be attributed to an individual arm. A separate cold release test build took 6m52s. The engine itself is interpreted and has no Rust rebuild requirement.

| Arm | Planning s | Inference s | Physical final action incl. setup and cleanup s | All wall s | CPU s | Wall s / success |
|---|---:|---:|---:|---:|---:|---:|
| P direct |0.003|0|1.004|1.054|1.106|0.0167|
| R real exploration |2.860|0|0.903|3.800|3.850|0.0603|
| F demand simulation |2.007|0|0.782|2.832|2.866|0.0450|
| A Qwen |0.003|254.874|0.806|256.959|999.890|13.524|
| B check |0.011|237.509|0.588|239.344|935.832|11.397|
| C native |4.215|262.259|1.006|268.429|1028.299|10.737|
| D Phase 12 |7.595|264.829|0.642|274.036|1038.732|10.961|
| E Phase 13 |2.118|270.327|0.827|274.373|1059.216|10.975|

The denominator includes all attempts in total wall time, including failures and guard refusals. Costs include prompt preparation, search, observation, child CPU and measured server CPU deltas. C includes native launch and compilation. Setup, writes, extraction and cleanup are separately logged in each physical receipt. Blocked actions have no final execution cost. Recovery cost is zero under a single attempt. Python process peak RSS was 132,616 KiB shared across arms. The server was resident even for deterministic trials. Arm peaks are not independent memory measurements. The server was warm across prompts, with caching disabled. No separate per-arm server cold-start comparison.

E eliminated 257 of D's 402 exploratory calls, but saved no tokens or model calls. It cost 180.44 total tokens per success versus 196.16 for A, spending 784 more input tokens in total. F eliminated all 63 calls and 4,511 tokens versus E. Direct planning won because the public limit fully determines the optimum.

## Fresh simulation without an agent

Phase 12 spent 4.927 s cold versus 2.495 s for full and 2.151 s for demand. CPU was 5.035, 2.574 and 2.210 s. Full cold time included 1.268 s of fixture construction, 0.386 s in operations, 0.604 s reading results and 0.121 s cleanup. Setup plus acquisition took 0.841 s, overlapping those physical costs. Batch forecasting took 3.807 ms. The balance includes selection, checks and updates. [Summary](raw/summary.json) contains measured components. Timings are nested and cannot all be summed.

| Supported workload, 78 requests per domain | P12 cold ms | Full cold ms | Full warm ms | Direct ms | First profitable sweep |
|---|---:|---:|---:|---:|---:|
| Git |3420|1885|0.542|2230|1|
| SQLite |413|163|0.474|236|1|
| Files |175|68|0.547|41|2|
| Config |160|49|0.604|54|1|
| Socket |96|46|0.802|46|2|
| Dependency graph |221|81|1.436|84|1|
| Workflow |440|204|2.167|211|1|

For N identical sweeps compare cold + (N−1) × warm with N × direct. Direct uses independently timed whole-trajectory executions for the 546 supported tasks only. Full was cheaper on the mixed first sweep (2.495 vs 2.903 s), driven by Git. Warm replay used 6.572 ms. These are observed points from a single host with overlapping workloads, not stable ratios. Cache invalidation resets the amortization. Direct arithmetic remains faster when sufficient. No speed claim across unrelated production workloads.
