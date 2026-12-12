# Pipeline timing

`python3 scripts/phase8b_pair.py target/p8/engine target/p8/audited` runs the
controlled comparison, requiring GNU gprofng. Build binaries separately from
the frozen and current checkouts with cargo build --release --locked. The paired
runner copies them to Linux temporary storage. raw/pair500.jsonl records six
cold CLI launches per variant and checks original action IDs, independent replay
and safety. Phase 8A wall range 1557–2148 ms. Phase 8B wall range 1612–1973 ms.
JSON loading dominates. Shape timing includes matching. The compile timer includes
subset creation and cleanup. Initialization, serialization and teardown remain
inside total wall time.

Median planning and end-to-end times in ms from raw/ablation.jsonl follow.
Each cell uses five matched fixture seeds. The phases are ordinary UCS, physical
first-action snapshots and simulated first-action alternatives.

| Family | Ordinary | Snapshot | Simulated |
|---|---:|---:|---:|
| Git |49.9 / 491.4|286.4 / 687.4|120.2 / 595.2|
| SQLite |45.3 / 93.3|97.5 / 141.7|90.6 / 143.2|
| HTTP |42.2 / 1480.8|97.3 / 1627.0|98.8 / 1895.5|
| Configuration |29.3 / 160.7|58.6 / 186.6|60.8 / 203.0|
| Cross |59.6 / 2072.7|590.3 / 2890.3|225.2 / 2275.8|

Git and cross-system lookahead benefited versus physical copies. Ordinary
planning produced the same cost fastest in every family in this retest.
All 65 snapshot and simulated first-step states agreed. Snapshot creation costs,
CPU, switch counts and I/O counters are retained in the raw rows. Disk activity
is affected by caching. Full process-tree memory and counterfactual recovery
cost are not isolated.

The optional OR-Tools route completed the median 42-task assignment batch in
32.80 ms versus 1004.49 ms for cold Rust invocations. An in-process adapter
and a CLI are different deployment boundaries. Fast Downward launch, translation
and planning medians were 3799–5285 ms versus 23–28 ms for Rust on the small
release models. All costs agreed. No kernel superiority follows. See
raw/industry.jsonl for exact versions, translation scope, actual search details,
verification evidence and per-task timings.

The next measured optimization opportunity is input construction and decoding.
Avoid changing schema or adding a cache without a new compatibility study.
No fresh CPU flame graph, hardware-counter trace, cold-to-cold OR-Tools comparison
or diagnostic logging overhead experiment was completed.
