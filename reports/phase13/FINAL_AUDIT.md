# Post-freeze engineering audit

The [independent aggregation](../../experimental/phase13/audit.py) reconstructs the manifest, compares every final executed result with a second arithmetic specification, checks verification labels across arms and recomputes selection success against the public limit. A secondary artifact replay checked each arm. The same team wrote both implementations. No external audit or independent deployment is implied.

1. **Why 361?** The repaired policy required exact observations for each of 350 cells and cleared 11 purchase confirmations when its rules changed.
2. **Unnecessary calls?** Eleven are demonstrably redundant under unchanged deterministic semantics. No complete contract justified deduplicating the others.
3. **Eliminated?** Eleven. The 80% target failed.
4. **Reuse errors?** No mismatch among 301 fully reused fresh paths (95% Wilson error 0–1.26%). The hidden-drift control produced a stale result when the adapter broke its contract.
5. **Information per probe?** Ranking used 168 discovery observations versus 380 sequentially, with four fewer correct forecasts. On demand used the fewest physical calls overall.
6. **First accuracy?** Unchanged historically. Fresh +5 correct, with uncertainty spanning no gain. The 99% target failed.
7. **Coverage?** All 546 eligible cases certified after confirmation (95% Wilson 99.30–100%), 42 intentionally unsupported.
8. **Correction and generalization?** Each learner achieved 178/184 on shared unseen starts. Correction improved a subset but exhausted the family in 15 sessions. No demonstrated generalization advantage.
9. **Symbolic versus hybrid?** Historical parity with less inference supports symbolic defaults. No new neural proposal comparison.
10. **More capable Qwen?** A gain from 19 to 25 successes is statistically inconclusive. All simulated variants returned identical choices.
11. **First action?** Same six-task net improvement, with seven paired losses. The model systematically omitted option zero. Deterministic planning solved 63/63 (94.25–100%).
12. **Model savings?** E saved zero model calls or tokens over D. The deterministic planner removed 63 calls and 4,511 tokens.
13. **Direct planning?** Public arithmetic beat every alternative. Avoid simulation when the declared constraint already gives the answer.
14. **Economics?** Shared prefixes and expensive setup favored reuse. Cheap file and socket fixtures required a second sweep. Transfer depends on trusted snapshot lifetime.
15. **Training?** 297 positive, 249 negative and 42 unsupported records are replay inputs. All rewards remain null. Alternative endpoints are unconfirmed.
16. **Deployment blockers?** Silent drift, poisoned observations, bounded action semantics, external races, missing process-tree limits and inadequate independent assurance.
17. **Strongest result?** On a fixed 546-request contract, exact scoped composition cut physical steps from 1,084 to 458 with independently checked outcomes. Against the otherwise matched no-reuse arm, the reduction was 948 to 458. This benefit does not require model inference.

## Stable path

Rust source and Cargo manifests match bdcb0d3. The Phase 10 kernel reran 750 measurements. At 100,000 slots, median local one-change adaptive latency was 8.506 µs versus archived 8.096 µs. Dense fan-out at 100,000 changes cost 179.6 ms versus 150.2 ms. Phase 11 profile F at one million slots reported a 35 ns median snapshot, zero allocations and 28.19 µs median write. Release tests were 68/68. The replay matched 1,299/1,299 permitted transitions (Wilson 99.71–100%) and all 10,000 assignment cases (99.96–100%). These checks do not rerun every historical industry comparison.

The five paired negative controls per worker used the identical F binary with interleaved placebo labels. Single-worker medians were 464,004 and 396,094 episodes/s (85.36%). Dual-worker medians were 677,635 and 654,271 (96.55%). One sample missed the 95% gate. The adaptive layer is absent from both paths. Throughput variation on the same binary prevents claiming a measured sub-5% bound or attributing a slowdown to Phase 13. See [controls](raw/control/), [kernel](raw/kernel.jsonl) and [profiles and replay](raw/core/).
