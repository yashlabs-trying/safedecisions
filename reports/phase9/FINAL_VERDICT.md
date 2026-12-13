# Phase 9 decision

**CONDITIONAL GO for supervised local examples. NO GO for enterprise pilots or unrestricted use.** Frozen implementation a9b5028, sealed inputs 54c9b6b, reference afd11d6. No push, publication, paid inference or cloud compute. No Phase 10 work.

| Gate | Disposition | Evidence and boundary |
|---|---|---|
| A Security | CONDITIONAL GO | 62 envelope, native and isolation checks passed in generated environments. No general isolation assurance. |
| B Correctness | CONDITIONAL GO | 52 Rust tests, historical parity and permitted transitions passed. One first-pass fixture error, successful separate replay. |
| C Concurrency | CONDITIONAL GO | 120 scheduled changes detected, 90 verified recoveries and 15 safe stops. No strong guarantee against racing writers. |
| D Resources | NO GO | 25 targeted probes passed. Sampled aggregate limits can overshoot and host-wide enforcement is incomplete. |
| E Performance | NO GO | Dense 500 regressed and missed target. No general competitive speedup. |
| F Simulation | GO within measured scope | Git and cross-system snapshot exploration cost fell. No advantage over direct planning established. |
| G Integration | CONDITIONAL GO | Clean WSL staging and fixed v2 examples passed. Raw tools retain different contracts. |
| H Strong model | BLOCKED / UNTESTED | No authorized credential or spend. |
| I Pilot | NO GO | Security, concurrency and resource guarantees remain too narrow. |

## Engineering answers

1. No blanket P0 closure. Numeric equality, ambiguous input and aggregate grounding reproductions were addressed. C01 and R01 are only contained within stated limits. See ISSUE_LEDGER.json.
2. No stale dispatch observed in the scheduled cases. A racing writer can still invalidate a plan in the final interval. No shared execution support.
3. Worker processes have hard individual limits and a wall supervisor. Tree limits are sampled. Direct library calls lack full enforcement.
4. Single scheduled changes recovered in 90/90 cases. All 15 repeated changes exhausted recovery safely. The separate historical local and full recovery modes each completed 45/50, with median 51.13 and 50.24 ms. Local reused 30 plans.
5. Removed mutable consumer imports, lossy equality and repeated candidate increments. Rust grew 70 lines overall. No new mandatory crates.
6. The paired dense 500 pipeline was 15.8% slower. Sparse 5,000 improved from 223 to 210 ms while sparse 10,000 rose from 383 to 410 ms. No consistent improvement.
7. Dense 500 median 335,000 KiB, sparse 10,000 median 111,292 KiB. Worker tree peak sampled near 180 MiB in the short soak. These cover different workloads.
8. Largest verified points were 500 dense and 10,000 sparse. Above 300,000 edges the generator abstained. Hardware breaking point unknown.
9. Native matching and ordering took less internal time on the measured unweighted DAGs. Warm OR-Tools integration won and supports additional constraints. Cold native led through 250 in the tested harness.
10. No measured Fast Downward superiority. Equal costs across 25 pairs. Larger sequential tasks remain untested.
11. Simulation saved 65 native exploratory operations against physical snapshots. Median Git and cross planning savings were about 55 and 107 ms.
12. All 25 cost comparisons tied across modes. The evidence supports reduced exploration cost only. Direct UCS remains sufficient for these objectives.
13. Strong-model inference savings are unknown. No model preflight or expense.
14. Arbitrary goals, external repositories, hostile paths, arbitrary migrations, general conflict resolution, arbitrary subprocesses and shared infrastructure remain outside v2. Weighted and multidimensional solving is optional and external.
15. No universal sandbox, authenticated services, atomic cross-system commit, durable rollback or long-term assurance. Review SECURITY_QUALIFICATION.md and CONCURRENCY_AUDIT.md.
16. An enterprise pilot is not justified. PILOT_READINESS.md defines local review scope.
17. Gate F passed narrowly. A, B, C and G have conditional evidence only.
18. D, E and I failed full acceptance. H remains blocked.
19. Public claims may report the fixture scope, pinned builds, exact measurements, limits and verified outcomes. The first sealed run completed 23/30, correctly abstained on six and had one harness error. A separately identified rerun passed.
20. Avoid claims of complete qualification, general security, zero risk, superior decisions, unrestricted production readiness, guaranteed latency, universal solver wins or inference savings.

See BEFORE_AFTER_SCORECARD.md, FRESH_CONFIRMATION.md, COMPETITOR_COMPARISON.md and raw/summary.json. Individual trial records take precedence over aggregates.
