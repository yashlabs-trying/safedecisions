# Drift and bounded repair

Run `python3 scripts/phase8_recover.py`. Five matched seeds for each event, rotating
order. `raw/recovery.jsonl` records both fingerprints, changed modeled facts, old and
new actions and independent verification. The 100 original receipts were invalidated.
For each strategy, 45/45 feasible trials passed and five capacity reductions left
no plan within the bound. Thirty of fifty local attempts retained an unchanged or
shortened suffix. The rest fell back once. Timings include fresh observation and
reverification and exclude execution, fault injection and final checks.

| Event | Local median ms | Full median ms | Local reuse |
|---|---:|---:|---:|
| Git ref moved |55.63|60.40|5|
| Concurrent database update |53.65|51.16|5|
| Deleted file |49.74|53.14|0|
| Modified settings |47.60|48.69|5|
| Port occupied |50.97|50.69|0|
| Two service processes killed |83.42|65.48|0|
| Committed link then failed transaction |44.06|48.67|5|
| Capacity reduced |43.24|54.43|0|
| Interrupted after two operations |85.94|80.64|5|
| Manifest advanced |69.90|82.75|5|

Local repair filters already satisfied constant writes and rechecks every remaining
dependency, simulated effect and goal. A fresh whole-plan safety verdict is required.
This is restricted to fixture equality predicates, not arbitrary expressions.
No consistent latency win. The ref test moves an unrelated branch and the database
test preserves the concurrent update. Neither authorizes arbitrary conflicting edits.
The harness detects scheduled drift, not every race between observation and action.
Cross-system updates are not atomic. An initial development injection rewrote
settings with an identical value. The unchanged fingerprint correctly stopped the
test. The separate recovery experiment now advances the manifest.
