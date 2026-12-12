# Scale and termination

Run the scale section of scripts/phase8b_retest.py. See raw/scale_audited.jsonl.
Five fresh processes each, one thread, median and maximum in ms. The maximum
is also the nearest-rank p95 at this sample size.

| Jobs | Edges | Median | Max | Matching and ordering | Verification |
|---:|---:|---:|---:|---:|---:|
|10|100|77.12|114.37|0.39|0.02|
|50|2500|82.32|115.57|0.47|0.05|
|100|10000|157.39|200.46|0.08|0.11|
|250|62500|434.16|522.09|1.43|0.24|
|500|250000|2243.27|2846.60|3.08|0.57|
|1000|8000|204.94|217.54|0.98|1.49|
|5000|40000|542.37|593.31|5.42|31.16|
|10000|80000|639.12|736.74|4.24|82.83|

All 40 plans passed replay. The dense targets for 250 and 500 were missed
in this run. The eight-edge sparse 1,000 and 5,000 targets passed. Sparse 10,000
completed. The historical and audited runs varied in host load and parent size.
See BEFORE_AFTER_SCORECARD.md for a separate alternating-order control.
The dense input remains quadratic. Resource caps for scaling are 30 CPU seconds
and 3500 MiB virtual address space per child. This is not a cap for the generator.

src/assign.rs:134–213 no longer recurses on the graph. A 10,000-job chain
requiring a full augmenting path, dependency ordering and a cycle test passed.
General search remains exponential. No universal breaking point, exhaustive
memory ceiling, cooperative cancellation or worst-case solver bound was established.
