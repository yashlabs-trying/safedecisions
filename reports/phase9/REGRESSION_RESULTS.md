# Regression disposition

Compare baseline and raw tests.txt, historical.jsonl, engineering.jsonl, confirmation.jsonl and negative_controls.json. 51 original Rust tests and one added test passed. No historical success flag changed across 205 rows.

| History | Rows | Success flags true |
|---|---:|---:|
| Phase 3 |30|22|
| Phase 4 |30|21|
| SQLite snapshots |15|8|
| Phase 5 |42|33|
| Changed slot |8|8|
| Phase 6 |30|25|
| Phase 7 |50|45|

The other flags include no-plan and unclassified outcomes. Two snapshot rows have no success flag. Parity alone cannot certify every historical failure. Phase 8 held at 45 verified feasible, four bounded misses, one unsupported. Ten additional confirmations passed. The seven deliberate verifier mutations were rejected. Historical results are replay evidence. The separately sealed sample is described in FRESH_CONFIRMATION.md.
