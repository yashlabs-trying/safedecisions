# Track A

examples/kernel.rs uses the identical generator against the Phase 9 library and candidate. 750 rows per version, 150 distinct cells with five repeats. Sizes 100, 1,000, 10,000 and 100,000, mutation counts one and 0.1%, 1%, 10%, 25%, 50% and 100% after integer rounding and deduplication. Local rules, eight-level chains, fan-out eight, bounded global sum, global invariant and mixed rules. Every case checks full reference successor and invariants before timing. The permanent differential suite covers rewards, termination and errors. Use raw/kernel9.jsonl, raw/kernel10.jsonl and raw/final/kernel.jsonl. The kernel sweeps ran sequentially. Adaptive versus nonadaptive order alternates within each sweep. Host load varied. Large cross-revision differences require replication on isolated hardware.

| One changed entity | Phase 9 µs | Intermediate µs | Final µs |
|---|---:|---:|---:|
| Local 10,000 |5.47|7.01|2.35|
| Mixed 10,000 |39.12|6.62|2.15|
| Sum 10,000 |2.46|3.49|3.63|
| Global invariant 10,000 |460.54|802.47|904.24|
| Local 100,000 |50.38|85.16|8.10|
| Mixed 100,000 |346.44|68.09|8.32|
| Sum 100,000 |37.67|32.28|5.10|
| Chain 100,000 |404.57|768.80|48.19|
| Fan-out 100,000 |564.31|705.78|48.60|
| Global invariant 100,000 |5399.40|6685.66|5338.82|

The final 100,000-entity sparse local sample implies roughly 123,500 transitions/s. The eligible global sum improved 7.39× there. The 10,000 sum regressed. An invariant that explicitly quantifies every object still scans the array. A fully dense 100,000 sum took 20.45 ms against 17.24 ms previously. There is no universal dense win.

## Mechanisms

For a foreach rule, a changed global dependency requires testing all objects. If no fixed slot or whole-variable input changed, only changed bound indices can influence it. src/exec.rs uses the same direct-object collection for these mixed rules as for local rules. Simultaneous writes, topological order and per-object deduplication are unchanged. Compiled reward, terminal and invariant expressions reuse the transition scratch environment. No separate reverse graph or learned controller. Raw rule_slots reports evaluated objects or delta terms. Full scan counts and allocation counts are UNTESTED. The old quarter-slot dense fallback can misestimate fan-out. No evidence supports a single improved universal switch, so it remains unchanged.

raw/chunks.csv columns are slots, repetition, width, writes, microseconds, additional payload bytes. Seven alternating samples. A 100,000-slot single write took about 35 µs at width 64 and 4.5 µs at 512. A wider first write clones up to 8 KiB instead of 1 KiB, while cloning far fewer directory references. src/state.rs keeps 64 below 16,384 slots, uses 256 below 65,536 and 512 above. Explicit widths are preserved. At 100,000 entities the final one-source sum fork took 4.70 µs, the two-array local fork 7.01 µs. The target is conditional on total slots. The paired health_00 medians were 2.15M and 2.75M/s. The old 3.50M/s target was missed even by the rerun reference. The cause cannot be isolated to code changes.

Whole sweep peak RSS was 310,452 KiB baseline and 301,468 KiB final. It includes fixture generation, metadata and dense effects. Final user and system CPU were 78.13 and 5.87 s. No claim that a single episode needs this memory.
