# Final scorecard

Phase 9 here means a local rerun of c721339 unless marked historical. Raw results under raw/final take precedence. Original archived CLI times were 767.84 ms and 410 ms. Host variability makes the paired rerun more useful. Times in milliseconds unless specified.

| Measure | Phase 9 | Phase 10 |
|---|---:|---:|
| Dense 500 bytes |108945975|3858|
| Dense build / encoding |1935.41 / 8027.28|0.92 / 16.96|
| Dense load / compile |937.23 / 147.58|3.92 together including validation|
| Dense warm verified planning |UNTESTED|0.204|
| Dense prepared CLI |1232.80|40.05 compact, 1738.30 verbose|
| Dense generation through CLI / external replay |12247.04 / 12251.38|57.39 / 62.19|
| Sparse 10k prepared CLI |887.17|86.38 compact, 815.24 verbose|
| Sparse generation through CLI / replay |4501.78 / 4576.60|232.54 / 306.54|
| Sparse local 100k transitions/s |19849|123500|
| Sparse bounded sum 100k transitions/s |26546|196000|
| health_00 transitions/s |2.15M|2.75M|
| 64 alternatives/s normalized, restart vs shared on final |UNTESTED|54400 → 502400|
| Solvable candidate checks / expansions |12075 / 805|25 / 5|
| Branch payload, 255 health forks |UNTESTED|64 B shared, metadata excluded|
| Dense process median peak RSS KiB |335148|3568|
| Kernel sweep peak KiB |310452|301468|
| First-attempt real permitted effects |1299/1299 historical|1299/1299|
| Held-out service forecast |UNTESTED|10/20 frozen, 15/20 refreshed, 20/20 corrected|
| Held-out file correction |UNTESTED|0/10 assumed → 10/10 corrected|
| False SAFE / false UNSAFE in labeled real suite |0 / 0 historical|0 / 0|
| Aggregate counterexamples outside historical suite |4 distinct false SAFE|0 reproduced after repair|
| UNKNOWN in service predictions |UNTESTED|0/20|
| Engineering coverage |49/50 historical|49/50 including four bounded negatives|
| Exploratory real operations, B / C / D |65 / 0 / UNTESTED historical|65 / 0 / 0|
| Lifecycle ms per verified success, cold A / B / C / D, arithmetic mean |UNTESTED here|1057 / 1295 / 1186 / 984|
| Reset-only implied rate |UNTESTED|6.76M/s from 148 ns median|
| Sustained episodes/s |UNTESTED|100 paced for 30 min final|
| Production Rust / Python lines |7002 / 1033|7382 / 1033|
| Mandatory direct crates / inference tokens per transition |2 / 0|2 / 0|
| Native installation bytes, executable only |1540264|1598792|
| Startup median / p95, usage exit |16.04 / 20.92|14.97 / 18.17|

The new optional batch executable is another 1,096,952 bytes. Dynamic system libraries, build dependencies and optional comparator environments are excluded. See BASELINE_AND_SOURCE_AUDIT.md for reproduction, COMPACT_COMPILATION.md for competitors and RESOURCE_AND_RELIABILITY.md for operating boundaries. No global UNKNOWN rate is inferred across unrelated test sets.
