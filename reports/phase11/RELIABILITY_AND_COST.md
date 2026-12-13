# Sustained CPU execution

examples/sustain11.rs runs two deterministic streams of 500,000 reset episodes each. Both streams are replayed sequentially and on separate CPU threads sharing one immutable Program. Every episode forks twice, flips a pseudorandom bit, repeats that action on the sibling, checks exact successor identity and applies a second random flip to the first branch. A checked sum, local quantified invariant and total limit are evaluated. Every hundredth episode also replays both steps with ReferenceExecutor. The host tracks RSS every 10,000 episodes per stream.

| Isolated run | Wall seconds | Episodes/s | User + system CPU seconds | Peak KiB | Sampled RSS first → last KiB |
|---|---:|---:|---:|---:|---:|
| Phase 10 single |17.544|57000|17.32|8208|3796 → 3800|
| Phase 11 single |3.154|317100|2.99|8152|3724 → 3788|
| Phase 10 two workers |11.410|87640|21.98|8148|3816 → 4020|
| Phase 11 two workers |1.639|610100|3.12|8164|3792 → 3988|

One million episodes per row. Measured wall speedup was 5.56× single and 6.96× concurrent. Two workers improved final throughput about 1.92× but used 4% more CPU. This is a fixed short workload with periodic full checks. Both seeds produced identical final rolling digests in each run. Digest equality supplements exact state assertions. Every F stream reported 500,000 hits and 1,000,000 misses. Only two million primary transition calls and one million duplicate checks occurred per run. Repeating these seeds does not generate independent training data.

## Cost in measured resource units

| Run | CPU seconds / 1000 episodes | Estimated MiB·s / 1000 episodes | CPU seconds / million primary steps |
|---|---:|---:|---:|
| A single |0.01732|0.06510|8.660|
| F single |0.00299|0.01166|1.495|
| A parallel |0.02198|0.04321|10.990|
| F parallel |0.00312|0.00617|1.560|

CPU includes initialization, sibling replays, assertions, reference sampling and logging. Memory-time uses mean sampled process RSS times elapsed duration, divided by episode count. Samples are spaced by work rather than wall time. GNU time peak includes startup and the timeout wrapper. The final single-worker CPU reduction was about 83%. Cost per independent verified batch is reported in RL_READINESS.md. No monetary rate or inference cost is assumed. No end-to-end training claim.

## Limits

The Phase 10 paced harness independently completed 540,100 episodes in 55.39 seconds using ten-millisecond pacing. The change reproduced the episode count and failure checks, without matching the historical duration. Initial million-episode samples ran under varying host activity. Only raw/A/isolated and raw/F/isolated are used above. Each observed run was bounded by a process address limit and timeout. No runaway RSS, divergence or crashes were observed. The million-episode workload lasts seconds. It provides no hour-scale final uptime guarantee. Session budgets remain cooperative, individual full evaluations can run past a deadline, and process-tree quotas remain unqualified.
