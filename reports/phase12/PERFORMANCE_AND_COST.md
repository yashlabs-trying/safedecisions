# Performance, stability and discovery cost

## Frozen Rust path

The original Phase 11 profile and release binaries matched all recorded hashes. The initial rerun used five one-million-episode runs for each worker count. All ten runs returned the same two seed digests. Single-worker sampled RSS spanned 3,724–3,828 KiB and two-worker samples 3,760–3,964 KiB. Ten million total episodes here are repeated workloads, not unique experience. This stresses resets, simultaneous siblings and periodic reference checks over short runs. It does not qualify a multi-hour service.

| Metric | Phase 11 archive | Fresh baseline |
|---|---:|---:|
| Single-worker median episodes/s |317082|273219|
| Two-worker median episodes/s |610091|371481|
| Single-worker CPU seconds / million |2.99|3.44|
| Localized random quantified step |8.20 µs|7.64 µs|
| Snapshot |60 ns|65 ns|

Phase 10 versus Phase 11 same-day first write was 7.26 versus 6.77 µs. The earlier first-write latency regression was not stable across runs. The extra private directory allocation still exists. Deep low-reuse stepping was 7.13 versus 8.57 µs. Exact equality, prediction copies and eviction have little benefit on this trace. Keep replay disabled unless measured reuse pays for it. No core change was justified for this experiment.

After discovery and model inference, five alternating negative-control pairs relabeled the identical known-environment executable. Single-worker medians were 273,287 and 265,166 episodes/s (97.0%). Two-worker medians were 410,319 and 385,337 (93.9%). The 95% target was missed in the latter sample. The binary is identical on both sides, so these are measurements of host variability. They give no evidence that adaptive discovery runs at the same speed. The Rust src directory and default dependencies are unchanged. All 68 release tests passed, as did the 1,299 permitted real transitions. Ten thousand assignment checks had no disagreements. The 180 negatives include 36 forced changes when deliberately bypassing the gate.

## One-time learning

The original F run used 313 acquisition probes across 16 deterministic evaluation environments, 19.56 per environment. Counting all 24 tasks including partial cases gives 907 probes. Validation draws and final grading are additional evaluator work. Probe caps were 250 per environment per policy. The local prior study used 60 calls for 24 environments, 26,626 input and 178 generated tokens, 867.36 s of local inference. The deterministic evaluation subset accounted for 625.26 s. F acquisition itself took another 0.892 s elapsed and 0.892 CPU seconds on that subset, excluding prior generation, compilation, independent grading and initialization. The four benchmark learners were timed separately. A host process high-water mark of 27,960 KiB excludes the model server and native child. Total evaluation process user/system CPU was 7.78 / 2.31 s including child accounting, with time waiting for proposals. Model-server CPU and peak RSS were not separately measured.

The symbolic control achieved the same 347 correct outcomes without neural inference. The model prior offered no net accuracy advantage. At the blind result the prior and F acquisition alone cost roughly 1.80 wall seconds per correct deterministic prediction on a single pass. G reused knowledge with zero additional acquisition probes, but also inherited three errors. This cannot justify using unconfirmed predictions.

The native bridge compared 1,736 learned state/action cells against reference recomputation and the selected typed rule. Median throughput across deterministic evaluation environments was approximately 392,829 native calls/s including resets and forks in timed loops. These repeated calls check model execution. Their count is not a count of observed external transitions.

## Corrected policy and recurring cost

The post-hoc symbolic audit needed 313 discovery and 361 confirmation calls for 350 distinct evaluation inputs. The first pass thus costs more than direct execution. In the 20-pass replay after confirmation, 350 queries used the native-checked table and 6,650 hit the exact runtime cache. On the 7,000-query scenario charging all 674 calls upfront, the modeled reduction is 90.37%. This assumes identical inputs, no drift, a trusted reset oracle and the full 20 passes. The initial 350 queries without readback had zero verified coverage under the corrected rule.

The separate repeat_cost experiment alternates three kinds of cost boundaries in five trials per environment. It compares one direct sweep with 20 loops over the same confirmed cells and normalizes per request. All external readbacks agreed. Median store restore time across environments was 12.21 ms. The weighted sum of per-environment medians over 350 requests was 24.58 ms direct versus 1.57 ms simulated. This is a workload mix estimate, not a stopwatch time for a single run.

| Workload | Warm ratio, direct / model | Estimated requests to break even |
|---|---:|---:|
| SQLite (3 fixtures) |50.3–68.5×|488–505|
| Disposable files (3 fixtures) |24.9–56.5×|445–996|
| Other bounded software fixtures (10) |2.1–3.0×|8129–21235|

The direct database and file timings include constructing temporary state. The file fixtures materialize modeled updates and read them back. Their timings do not represent production Git, enterprise services or persistent databases. The 10× warm target holds only for the first two groups. Break-even divides measured symbolic acquisition, extra readback and runtime construction cost by median direct minus simulated cost. It excludes neural inference, server startup, engineering and operating fees. The original LLM-assisted analysis in raw/summary.json instead required tens of thousands to millions of queries even under its optimistic verification policy. These are different policies.

Sixteen independently checked single-step experience records took an average 403 µs for the instrumented Python episode step including provenance hashing. This excludes the independent grader's readback. The agent report separately includes grading and inference cost. No rented infrastructure, GPU training or paid API requests were used. The ten-hour rapid qualification bound was sufficient. Raw details are in baseline/, control/, results.jsonl, summary.json, posthoc.json, repeat_cost.json and experience.jsonl.
