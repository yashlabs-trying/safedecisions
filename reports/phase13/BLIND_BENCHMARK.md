# Sealed confirmation

Commit e816cf0937285aa78fe415740ac27529e5ae194d froze the [manifest](raw/manifest.json), code, [protocol](PROTOCOL.md) and evaluation before final scoring. Development and calibration each contain seven configurations and 196 cases. Final contains 21 configurations and 588 cases. All 35 use a common scalar transition contract. Changing parameters, combinations and exclusion points is a narrower distribution shift than moving to unseen engineering systems. The manifest was accessible to the experiment author. This is a procedural split with an independent readback, without external blinding.

The grader operates disposable Git indexes, SQLite patch tables, revision files, JSON settings, a local socket pair, local dependency graphs and a SQLite/file workflow. It executes an entire trajectory separately, reads the persisted state or protocol response, checks completion and cross-checks a separate arithmetic oracle in audit.py. The service fixture is an in-process socket exchange. Most non-SQL guards are implemented in the adapter. No live external service or package installation is evaluated. These are controlled workflow probes.

| Final level | Exact first | 95% Wilson | Correct after confirmation |
|---|---:|---:|---:|
| 1, single step |147/147|97.45–100%|147/147|
| 2, variable length |126/126|97.04–100%|126/126|
| 3, changed epoch and exceptional rejection |248/273|86.83–93.72%|273/273 (98.61–100%)|
| 4, unavailable contract |0 attempted|42/42 abstentions (91.62–100%)|unsupported|

The first three levels yielded 521/546 correct (95.42%, 93.33–96.88%). The overall yield before correction was 521/588. Final precision was 546/546 (99.30–100%), coverage 546/588 (92.86%, 90.49–94.67%) or 546/546 eligible. UNKNOWN was 42/588 (7.14%, 5.33–9.51%). Incorrect verified results and false acceptance under the simulated gate each occurred 0/546 times (0–0.70%). No autonomous permissions were issued. Error intervals assume exchangeable cases and understate uncertainty from shared fixtures.

Independent final grading used 588 separate full executions once across all arms. The full candidate used 168 acquisition and 290 additional step calls. Evaluation cases were never used for policy tuning. [Raw dev](raw/dev.jsonl), [calibration](raw/cal.jsonl), [final](raw/final.jsonl), [summary with intervals](raw/summary.json) and [cross-check](raw/audit.json).
