# Test J — Core Performance, Economics and Computation Cost

## Core preservation

- Production Rust core (`src/`) unchanged; frozen REALITY-QUAL evaluator unchanged.
- `cargo test --release --locked`: **68 passed, 0 failed** across 13 test binaries/doc runs.
- Differential transitions, snapshot/branch isolation, incremental execution and planning tests all pass as in baseline.
- Learned models compiled and executed natively: 120/120 compile/run complete; 18/18 10,000-step runs exact (180,000 transitions).

## Core benchmark (unchanged engine, local invocation)

- Local incremental (1000 entities, batch 1): **3,644,368 transitions/s**, speedup vs reference 70.8×, compile 0.68 ms.
- Branch memory reduction: 97.67%; fork vs full copy 245×; branch fork 0.0032 µs.
- Full tables: `reports/phase17/raw/core_bench.json`.

## End-to-end environmental-intelligence cost

| Measurement | Value |
|---|---:|
| Frozen-suite discovery median actions | 399.5 |
| Frozen-suite discovery median interactions (all reads/resets/snapshots/actions) | 900.0 |
| Frozen-suite discovery median wall | 3.68s/world |
| Frozen-suite total wall (120 worlds) | 986.5s |
| Test C total wall (168 budgeted runs) | 46.3s |
| Test I corpus wall | 32.8s |
| Learned FS simulation throughput (10k steps, driver JSON) | 1,016,088 transitions/s |
| In-memory Python real FS world throughput | 1,161,553 transitions/s |
| FS discovery cost (actions / interactions / wall) | 382 / 859 / 4.19s |
| Break-even vs frozen baseline real FS op (~27.26 µs/op) | ≈33k predictions (construction ~859 queries) |

## Economic interpretation

The simulation core remains fast. Construction cost (hundreds of interactions, ~4s
for FS, ~19s for SQLite in Python synthesis) dominates small one-off tasks, so learned
simulation is not cheaper for one-shot use. It becomes economically beneficial only
when many predictions are needed (roughly tens of thousands against real OS operations)
or when real actions are expensive/irreversible. End-to-end 3× cost reduction is **not**
demonstrated for the representative one-off workloads; report FAIL/PARTIAL.
