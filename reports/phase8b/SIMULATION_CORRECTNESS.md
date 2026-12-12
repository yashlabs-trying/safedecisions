# State transition replay

Run `python3 scripts/phase8b_retest.py fidelity` with prerequisites in
REGRESSION_RESULTS.md. 180 sequences at the frozen seeds produced 1,299
matching permitted outcomes and 180 rejected negative probes. The allowed
breakdown was 115 Git, 101 SQLite, 115 files, 324 HTTP and 644 cross-system.
No allowed-effect or multi-step mismatch was observed. All 36 forced duplicate
Git picks left rejection state as in Phase 8A. The guarded path rejected the
same action without changing the repository. See raw/transitions.jsonl and
raw/negative_controls.json. No claim is made about all rejected side effects.

The Rust reference step runs before the native operation. The next prediction
uses the previous predicted projection. A final check reads actual data independently.
The two Rust executors share expression semantics and permission checks. Their
differential tests cover incremental propagation, not independent correctness
of shared code. The Python fixture observation is the external comparison.

| State | Observed | Outside the model |
|---|---|---|
| Git | refs, status, staged entries, module versions, interruption, history | arbitrary patches, hooks and submodules |
| SQLite | schema version, staging, links, duplicates, source contents, integrity | arbitrary SQL and triggers |
| Files | fixed names, version values, artifact, pending write, content | hostile links, mounts and arbitrary permissions |
| HTTP | child liveness, readiness, health, dependency topology, local ports | all interleavings, remote health guarantees |
| Cross | joint projection, compatible reader output | distributed atomic rollback |

See scripts/phase8_world.py:267–340 and scripts/phase8_run.py:95–160.
A correct projection does not guarantee every unmodeled property.
