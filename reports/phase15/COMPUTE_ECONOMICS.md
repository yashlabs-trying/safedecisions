# Complete measured cost

Wall and CPU seconds per verified success include failed and unsupported requests in the numerator. Costs run from fixture setup through cleanup. Inference times are included inside the model arms. Each application starts in a fresh directory. The native bridge and model server are shared across requests.

| Condition | Optimal / 60 | Wall s | CPU s | Wall / success | CPU / success | Tokens / success | Probes / success |
|---|---:|---:|---:|---:|---:|---:|---:|
| A Phase 14 compatibility |0|1.29|1.33|—|—|—|—|
| B Qwen order |2|374.27|1481.95|187.135|740.975|4552|0|
| C symbolic only |30|8.86|7.83|0.295|0.261|0|0|
| D active |54|15.13|13.24|0.280|0.245|0|1.33|
| E proposal and validation |54|297.91|1133.78|5.517|20.996|113.48|1.33|
| F complete |54|14.71|12.69|0.272|0.235|0|1.33|
| G privileged |54|12.56|10.48|0.233|0.194|0|0|
| Direct exploration |54|16.02|14.21|0.297|0.263|0|6.06|

F executed 207 operations, 3.83 per success, beyond its 72 exploratory queries. The real-exploration control used a separate disposable copy to try prerequisites in lexical order and then applied the discovered path in the actual fixture. Of 327 attempts, 219 reached an actuator and 108 were deferred by preconditions. Counting dispatched probes alone gives a 67.12% reduction. Counting attempts gives 77.98%. Three calibration probes can require extra state setup, so callback counts are not counts of all underlying writes. The independent accuracy challenge and relocation checks are evaluation costs outside the deployed numerator.

### F stage breakdown

| Phase | ms over 60 requests |
|---|---:|
| Fixture construction |762.38|
| Inventory and state extraction |51.91|
| Intent parsing |5.15|
| Discovery and dependency tracing |657.93|
| Isolated calibration |1454.07|
| Graph lowering |4.81|
| Native decision round trips |38.29|
| Fresh revalidation |678.28|
| Authorized actions |1039.19|
| Independent physical grading |9983.37|
| Cleanup |36.28|

The native calls include 3.62 ms for deserialization, compilation or exact cache lookup, 5.78 ms search and 1.50 ms native verification and reference replay. The remaining time includes serialization, IPC and scheduling. No retry or recovery cost. Grading consumed about 68% of the full time. Unit Graph IR inputs averaged 902 serialized bytes. Native in-memory compiled object size was not individually instrumented. [Cache measurements](WORLD_MODEL_REUSE.md) are component results.

The [480-trial job](raw/final.time) took 120.61 s and peaked at 28,136 KiB. The [120 model trials plus 20 language checks](raw/models.time) took 772.90 s and peaked at 2,333,560 KiB. Their measured B and E trial totals plus standalone language inference account for about 732.18 s. The remaining 40.72 s includes launch, staging, logging and shutdown. Arm timers exclude this shared overhead. CPU includes child processes and sampled native and model-server ticks. Individual peaks are shared high-water marks. Offline release compilation of the bridge took 2m02s, separately from runtime. No price was assigned to electricity or labor. Paid inference expenditure was zero.

F saved 1.31 s versus physical exploration over one 60-task sweep. On these point estimates the operational advantage begins on sweep one. Charging the entire 122-second bridge build to F alone would need roughly 94 such sweeps. This illustrative estimate assumes stable repeated costs and no build charge for the competitor. Compiled caching saves time on the second compatible lookup. No new workload is guaranteed to amortize.
