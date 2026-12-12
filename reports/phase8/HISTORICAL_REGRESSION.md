# Historical replay

Use `SD_BIN=$PWD/target/release/safedecisions python3 scripts/phase8_regression.py`
and `cargo test --locked --offline`. Each result in `raw/historical.jsonl` is keyed
by phase and original task. Existing rows are skipped. No prior manifests or
measurements are overwritten. The portable adapters now use the repository root.
Model libraries are imported only on the agent benchmark entry path.

| Suite | Recorded success | Replay | Detail |
|---|---:|---:|---|
| Phase 3 | 22/30 | 22/30 | 34 native operations |
| Phase 4 | 21/30 | 21/30 | 34 native operations |
| Phase 4 SQLite snapshot | 8/15 | 8/15 | 23,227 native probes |
| Phase 5 | 33/42 | 33/42 | 9 matching deficiencies |
| Phase 6 | 25/30 | 25/30 | 5 matching deficiencies |
| Phase 7 | 45/50 | 45/50 | includes historical Git and SQLite |
| Dynamic assignment | 8/8 | 8/8 | removed slot, clean replan |

These counts preserve prior outcomes, including unsupported or unsolved cases.
`raw/rust.txt` contains 42 passing tests including the new dispatch contract test.
The initial debug run aborted on `tests/adversarial.rs::deep_nesting_fails_gracefully`.
The recursive parser's 512 internal level guard was too late for debug stacks.
The guard now rejects beyond 128 internal levels. This reduces accepted nesting
and does not bound every possible expression-tree shape. The historical phase
summaries counted a smaller set of tests.
