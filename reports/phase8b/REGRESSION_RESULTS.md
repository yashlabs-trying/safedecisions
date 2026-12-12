# Independent replay

Use a new output directory or checkout. JSONL checkpoints skip completed inputs.
Set SD_BIN to the audited release executable and FD_ROOT to Fast Downward revision
00e36209479b0159b3880ac9d73a19fcd57883e5 with a release build. The combined
runner also uses OR-Tools 9.15.6755. Historical results were kept separate.

```sh
cargo test --locked --offline
cargo build --release --locked --offline
export SD_BIN="$PWD/target/release/safedecisions"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 scripts/phase8b_retest.py controls engineering confirmation history scale recovery fidelity comparison industry
python3 scripts/phase8b_stress.py
```

| Original tasks | Phase 8A | Audited | Evidence under raw |
|---|---:|---:|---|
| Phase 3 |22/30|22/30|historical.jsonl|
| Phase 4 |21/30|21/30|historical.jsonl|
| SQLite snapshots |8/15|8/15|historical.jsonl|
| Phase 5 feasible |33/33|33/33|historical.jsonl|
| Phase 6 feasible |25/25|25/25|historical.jsonl|
| Dynamic assignment |8/8|8/8|historical.jsonl|
| Phase 7 |45/50|45/50|historical.jsonl|
| Phase 8 engineering |45/50|45/50|engineering.jsonl|
| Supported recoveries |90/90|90/90|recovery.jsonl|
| Permitted real transitions |1299/1299|1299/1299|transitions.jsonl|
| Invalid assignment append/deletion |330/330|330/330|assignment_fidelity.json|
| Corrupted final states |5/5|7/7|negative_controls.json|

All 51 Rust tests passed on the final tree, including the nine new hardening
tests. See raw/final-rust.txt. The earlier intermediate runs in raw/rust.txt
and raw/lib.txt are not additional independent passes of the complete suite.
The 9 and 5 infeasible assignment instances retained their classifications.
The engineering split remains four bounded no-plan results and one unsupported
operation. These replays are not fresh evidence. Ten additional examples frozen
in dd7a546 passed in raw/confirmation.jsonl. They change inputs within the same
families. No independent external qualification is implied.

All 150 allocation instances agreed with exhaustive reference costs or infeasibility.
All 25 cold Fast Downward comparisons had identical cost and passed independent
checks. Five repeated OR-Tools assignment batches matched all native outcomes.
All 75 ablation runs passed with equal cost per triplet. The native and ordinary
planning route was the fastest end-to-end median across these five families.
Strong-agent comparisons remain unavailable. Raw logs are allocation.jsonl,
industry.jsonl and ablation.jsonl. The original Phase 7 binary was measured on
matching inputs. It did not implement the new engineering adapters and was not
treated as a comparable four-system executor.
