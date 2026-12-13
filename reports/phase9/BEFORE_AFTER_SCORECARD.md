# Measured scorecard

The two revisions were rebuilt on WSL. Dense and sparse comparisons alternate binaries. Separate sessions for other rows may have different host load. See BASELINE_REPRODUCTION.md and raw/summary.json for scope, ranges and sampling.

| Metric | Phase 8B | Phase 9 |
|---|---:|---:|
| Rust src lines |6932|7002|
| Mandatory Rust dependencies |2|2|
| Release bytes |1523344|1540264|
| Help startup median ms |39.27|14.25|
| Idle memory |N/A|N/A|
| Maximum observed scale RSS KiB |335308|335144|
| Dense 500 median RSS KiB |335136|335000|
| Projection + compilation ms |85.36|93.63|
| Internal match/order ms |1.56|1.04|
| JSON load ms |502.49|598.84|
| Verification ms |0.465|0.472|
| health_00 transitions/s |3496112|2804656|
| Dense 500 wall ms |663.07|767.84|
| Phase 8 success wall ms, unpaired |451.44|213.87|
| Largest executed dense / sparse |500 / 10000|500 / 10000|
| Historical engineering and extra confirmation |45/50 + 10/10|45/50 + 10/10|
| Sealed Phase 9 feasible |UNTESTED|23/24 first pass|
| Real permitted transitions |1299/1299|1299/1299|
| Mathematical reference |150/150|150/150|
| Observed false SAFE on real negatives |0|0|
| Observed unsafe guarded executions |0|0|
| Unresolved critical exposure outside fixture boundary |unquantified|C01 and R01 remain limited|
| Scheduled drift recovery |UNTESTED|90/105, 15 safe stops|
| Supervisor and limit probes |UNTESTED|25/25|
| Native exploratory operations avoided |65|65|
| Strong model tokens per success |UNTESTED|UNTESTED|
| Strong model cost per success |UNTESTED|UNTESTED|

The supplemental case passed separately. Security evidence is finite. The worker adds Python code and process overhead beyond the Rust-only count.
