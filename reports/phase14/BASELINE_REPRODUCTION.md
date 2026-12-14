# Historical reproduction

Starting commit 1bc6f4c. The [archive inventory](raw/baseline_hashes.json) covers the Phase 13 reports, raw archive and source. The **E** trial from the original harness ran once on each of the 63 tasks with the same local checkpoint and prompts. Task zero served as the separate pilot. F and P from the previous harness ran alongside E as deterministic controls. Other historical arms were not regenerated.

| Route | Exact tasks | 95% Wilson | Exploratory operations | Tokens | Wall s | CPU s |
|---|---:|---:|---:|---:|---:|---:|
| E, Qwen after simulation |25/63|28.53–52.02%|145|4511|105.498|406.892|
| F, deterministic after simulation |63/63|94.25–100%|145|0|1.577|1.603|
| P, direct bounded arithmetic |63/63|94.25–100%|0|0|0.583|0.624|

All 63 original E choices matched, including incorrect ones. Timing varied from the historical host sample. The direct route maximizes a public quantity under a public limit. The model did no work on that route. This clears the system's historical targets of 50 and 57 successes and fewer than 100 probes via bypass. It cannot be counted as Qwen achieving those scores.

The [frozen trajectories](raw/history.jsonl) include executable readbacks, guard blocks, model receipts and per-trial timing. The same laptop, WSL environment, CPU server, fixed grammar, seed, zero temperature, single attempt and unchanged model were used. No API call was made.
