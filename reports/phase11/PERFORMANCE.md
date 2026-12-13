# Before and after

The isolated benchmark reuses the same deterministic program generator and trace on the same laptop. The randomized reset trace chooses among up to 100 fixed action IDs, so it has low immediate reuse but does not explore all 100,000 possible objects. Every update toggles an integer and propagates a derived change through the rule graph. Global checks evaluate forall on the derived array. Local checks read a fixed object. One sample includes reset, choice and a session transition. Deep samples run consecutively without resets. Timings include the instrumented allocator.

| Objects | Random global A → F ns | Random local A → F ns | Snapshot A → F ns |
|---|---:|---:|---:|
| 10 |1195 → 1047|840 → 981|73 → 60|
| 100 |6930 → 1300|1192 → 1040|120 → 93|
| 1000 |48461 → 1663|2033 → 1412|652 → 39|
| 10000 |399253 → 2635|3479 → 2490|1269 → 36|
| 100000 |3675742 → 8199|11944 → 8339|6262 → 60|

## Tail latency at 100k

| Session operation | Phase 10 p50 / p95 / p99 µs | Phase 11 p50 / p95 / p99 µs |
|---|---:|---:|
| Random quantified, 200 |3675.74 / 5322.28 / 7778.52|8.20 / 12.21 / 80.01|
| Repeated quantified, 200 |3998.59 / 5670.67 / 6724.46|0.566 / 0.650 / 0.722|
| Random local, 2000 |11.94 / 17.24 / 42.14|8.34 / 11.30 / 42.72|
| Repeated local, 2000 |11.55 / 14.27 / 30.55|0.414 / 0.483 / 0.551|
| Deep local, 1000 |6.85 / 8.15 / 10.65|9.00 / 10.71 / 36.65|

The random quantified step improved 448× with one hit in 200 lookups. Reciprocal medians imply about 272 versus 122,000 requests/s. This is a transition comparison, not isolated timing of the verifier. At 100k, setup through session creation was 150.30 ms in A and 124.96 ms in F for the global case, and 74.53 versus 153.54 ms locally. These single setup observations include fixture construction. No startup improvement is established. The retained expensive operations are mutation of a large shared directory, dense recomputation, full materialization and external verification.

## Sparse preparation

scripts/phase11_prepare.py provides write_compact for bounded, trusted unit assignment inputs. A single JSON encoding and binary write replaces many small streaming writes. It temporarily holds the encoded representation in memory. Retain streaming for large generic data. Ten paired trials alternated order. Every input matched the frozen SHA-256 and every witness passed independent replay including original IDs.

| Final CLI, ms | Build | Encode | Prepared CLI | From generation through CLI | Through Python replay |
|---|---:|---:|---:|---:|---:|
| Dense 500 streaming |0.98|1.86|36.66|39.67|42.82|
| Dense 500 buffered |1.24|0.51|37.18|39.23|42.88|
| Sparse 10k streaming |41.05|131.17|68.84|243.28|345.35|
| Sparse 10k buffered |50.95|22.08|74.53|150.47|231.07|

Totals measure whole trials including input hash readback. They are not sums of marginal medians. The sparse encoder improved 5.94×. Full replay remained above 200 ms. Median child RSS was 3530 and 8790 KiB for the buffered cases and excludes Python memory. The matching algorithm did not change. The small shifts in CLI time are not evidence of a faster solver. Search still uses exact state identity. See BASELINE.md, raw/F/prepare.jsonl and raw/{A,F}/isolated/profile.jsonl.
