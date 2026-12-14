# Why there were 361 calls

The [361-row ledger](raw/ledger.json) identifies every configuration, input, action, answer, previous estimate, local rule revision, discrepancy, callback and update timing. Each row was matched field by field against the historical extra history. There were no original per-call clocks. Values are replay nanoseconds. CPU covers the Python process, including observation and update. No final choice was recorded in this prediction experiment, so decision_change is null. permission_flip compares rejection versus acceptance at the time of the call.

| Primary reason at call time | Calls | Callback ms | Update ms | CPU ms |
|---|---:|---:|---:|---:|
| Essential independent verification under exact support |348|36.6565|23.4954|59.2728|
| Incorrect prediction requiring new evidence |2|0.0359|0.7634|0.7943|
| Redundant confirmation after rule revision |11|0.1742|0.4683|0.6238|

Remaining primary categories each have zero rows. Each first read was a new cell in a disjoint partition, without a verified complete transition contract or a cheaper independent answer. Exact support was required for certification even when the estimate happened to be correct. The 350 observations are necessary under this policy. They are not an information-theoretic lower bound for all possible systems. A complete formal action specification or independently checked dependency projection would change that problem.

The warehouse session acquired 36 cells, then revisited 11 purchases. Ledger IDs 134–144 point to the first observation of each. Changing the hypothesis discarded evidence for that action even though the fixture, state and semantics were unchanged. Two calls changed the current permission estimate (IDs 99 and 125). This differs from three erroneous *frozen* forecasts because intermediate updates change later predictions.

Keeping observed answers separate removed precisely 11 calls (3.05%). The [matched replay](raw/matched.json) acquired 313 training observations and confirmed 350 unique cells once. Five extra grading sweeps, 1,750 calls, tested cache agreement outside operational accounting. All 350 distinct cells agreed (95% Wilson 98.91–100%). Do not count repetitions as new independent evidence. This diagnostic skips Phase 12 persistence and native lowering. Its faster dictionary lookup is a component measurement. The target of 72 confirmation calls failed by 278.
