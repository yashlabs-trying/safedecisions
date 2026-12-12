# Before and after

Reference df1457f against the hardened Rust release. The 500-job comparison uses
six repetitions per binary in alternating order, the same dense JSON input and
a Linux temporary directory. See raw/pair500.jsonl, raw/heap_before.txt,
raw/heap_after.txt, raw/before.json and raw/after.json. Times are medians.

| Metric | Phase 8A | Phase 8B | Change |
|---|---:|---:|---:|
| Physical src lines |7002|6932|−70|
| Test lines outside src |774|916|+142|
| Direct Rust dependencies |2|2|0|
| Binary bytes |1534200|1523344|−10856|
| Help launch ms, 15 runs |15.72|14.39|−1.33|
| End-to-end plan ms |1794.95|1770.49|−24.46|
| CPU ms |1782.75|1763.64|−19.11|
| JSON load ms |1483.74|1470.61|−13.13|
| Shape and selection ms |101.69|83.38|−18.31|
| Projection and grounding ms |189.87|184.66|−5.21|
| Match and order ms, within selection |6.55|1.20|−5.35|
| Verification ms |0.84|0.67|−0.17|
| Peak child KiB, wait4 |335298|335254|−44|
| Allocation calls, 50 jobs |36895|36731|−164|
| Cumulative allocated bytes, 50 jobs |4105187|4099466|−5721|
| Engineering success |45/50|45/50|0|
| Successful engineering median ms, separate sessions |261.69|352.33|+90.64|
| Local recovery successes |45/50|45/50|0|
| Largest tested sparse job count |10000|10000|0|
| False SAFE in targeted probes |3|0|−3|

The table uses the first audited launch series in raw/after.json. A later
15-launch series for the identical binary in raw/final.json had a median of
28.80 ms. Startup improvement is not established. The final inventory includes
four additional support scripts and no subsequent native source changes.

The 1.36% end-to-end median difference is smaller than the run spread. Peak RSS
is essentially unchanged. Engineering timing regressed in the separate sessions.
Additional independent checks and varying system load are both plausible contributors.
No attribution from those observations alone. Both versions missed the 500 ms
target in the paired test. The earlier 499 ms median was session-specific.

Removed code is reported as a net line delta, with no invented dead-code count.
There is no idle daemon. Steady idle memory, full process-tree RSS, isolated
simulation throughput and a reliable critical vulnerability count were not
established. No safety conclusion extends beyond the recorded test sets.
