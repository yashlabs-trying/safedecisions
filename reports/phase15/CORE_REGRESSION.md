# Disabled path and regressions

No changes to src, Cargo.toml or Cargo.lock relative to the stable core. The bridge is an opt-in example. [Release tests](raw/core/tests.txt) passed 68/68, Phase 12 passed 10/10 and [Phase 13](raw/tests13.txt) passed 7/7. [Phase 14 verification](raw/tests14.txt) and historical replay passed. The reference checks covered 1,299 permitted transitions and 10,000 assignments without a mismatch.

Across [750 kernel observations](raw/kernel.jsonl), the 100k local median was 9.91 µs and full fanout 309.108 ms versus earlier 8.64 µs and 114.82 ms. This run overlapped compilation. Treat the worse numbers as unresolved timing variation. At one million slots snapshot p50/p95 were 37/47 ns with zero allocations and median write time 34.202 µs. See [core log](raw/core.txt).

The [paired control](../../experimental/phase15/control.py) alternated order over 12 pairs pinned to one CPU, one million episodes per measurement. Both labels execute the identical disabled binary. [Throughput ratio](raw/paired.txt) geometric mean 1.07414 with bootstrap 95% interval 1.00515–1.14681. The earlier 0.9116 slowdown did not repeat. Even identical code showed substantial label variation. This provides no evidence of a code speedup and cannot certify a 5% performance bound. No automatic modeling executes in the stable path.
