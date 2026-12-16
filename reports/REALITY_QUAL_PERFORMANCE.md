# REALITY-QUAL — Performance and Economic Feasibility

**Test:** L plus core benchmark suite and real adapter timings.  
**Hardware:** Apple M5, 16 GB unified memory, macOS 26.6.2, release build (`opt-level=3`, LTO thin).  
**Raw evidence:** `data/test_l_performance.json`.

---

## 1. Measured core benchmark

`target/release/safedecisions bench --sizes 100,1000,10000 --batch 1,10,100 --reps 3` completed in **3.96 s**. Selected local-coupling results (non-global incremental rule workload):

| Entities | Batch | Compile ms | Incremental µs/step | Reference µs/step | Speedup (ref/inc) | Inc transitions/s |
|---:|---:|---:|---:|---:|---:|---:|
| 100 | 1 | 0.29 | 0.26 | 1.91 | 7.43× | 3,881,610 |
| 100 | 10 | 0.03 | 0.73 | 2.26 | 3.08× | 1,363,520 |
| 100 | 100 | 0.09 | 5.80 | 4.01 | **0.69×** | 172,511 |
| 1,000 | 1 | 0.15 | 0.31 | 19.15 | 61.8× | 3,227,321 |
| 1,000 | 10 | 0.13 | 0.87 | 20.04 | 23.13× | 1,154,207 |
| 1,000 | 100 | 0.19 | 6.24 | 22.11 | 3.54× | 160,289 |
| 10,000 | 1 | 1.17 | 0.42 | 192.43 | **462.5×** | 2,403,615 |
| 10,000 | 10 | 1.09 | 0.95 | 197.65 | 208.9× | 1,056,803 |
| 10,000 | 100 | 1.12 | 7.61 | 198.17 | 26.0× | 131,416 |

Globally coupled 10,000-entity workload (aggregate every step): compile 1.018 ms, incremental 101.8 µs/step vs reference 272.8 µs/step, **2.68×** speedup, 9,824 transitions/s. This is limited by O(n) global aggregation/invariant work.

- **Branching / memory:** `bench` confirms sub-microsecond forks for small cases and large sharing savings; our independent Test A branch suite verified exact-state isolation and hash chains in 3,638 steps. The shipped benchmark reports 462× at 10k/batch1 and 0.69× at 100/batch100; **simulation is more expensive than reference recomputation in that dense small-batch workload**, and also slower on globally coupled workloads than sparse ones.
- **Compile cold/warm:** compile times in this table are sub-millisecond for the synthetic domain sizes; cold/warm component cache behavior is in Phase-15 reports (archived, not independently reproduced here). Our exact-request latency includes per-request compile and JSON serialization.

---

## 2. Interface latency (driver process, includes JSON, compile per request, IPC)

Measured through our independent `rq_driver` (each request contains the domain, so compile is included each time):

| Operation | n | p50 | p95 | p99 | Mean |
|---|---:|---:|---:|---:|---:|
| Single transition request | 1,200 | 52.9 µs | 64.6 µs | 77.2 µs | 57.8 µs |
| 100-step batched request | 120 | 226.1 µs | 248.4 µs | 262.6 µs | 229.9 µs |
| Per transition in batched request | — | — | — | — | **2.30 µs** |
| Verify 3-action plan request | 300 | 54.8 µs | 66.5 µs | 74.9 µs | 56.5 µs |
| Branch with 2-step prefix + 4 alternatives | 200 | 65.0 µs | 81.2 µs | 84.2 µs | 67.1 µs |
| Plan request (12-step simple goal) | 200 | 18.5 µs | 23.5 µs | 33.8 µs | 19.3 µs |

**Peak RSS:** the release CLI `bench` (1,000 entities) measured **4,587,520 bytes (~4.4 MiB)** maximum resident set size via `/usr/bin/time -l`. We did not run an extended soak; Phase-15 itself marks sustained aggregate process control unresolved.

---

## 3. Simulation vs direct real execution

| Workload | Real operation cost | SafeDecisions simulated cost | Ratio (ignoring modeling/setup) |
|---|---:|---:|---:|
| Filesystem mixed write/chmod/delete (real OS) | 27.26 µs/op (1,250 requested ops, 34.1 ms) | 2.15 µs/transition (10,000 steps, 21.5 ms; **464,349 transitions/s**) | **12.66× cheaper** |
| SQLite mixed add/set/remove (real DB with trigger/FK) | 342.2 µs/op (600 ops, 205.3 ms) | Not directly timed for same schema; FS-like simulation is ~2 µs/t | Illustrative ~100× cheaper per op, but different adapter and not a controlled equal-correctness comparison |
| Real Python subprocess test | ~10–20 ms per spawn (not separately timed here; 75 step test with 25 subprocess steps ran within 1.17 s including setup) | model rule is sub-µs | huge raw ratio, but no automatic model construction |
| Global aggregate 10k entities | native OS equivalent not measured | 101.8 µs/step (9,824/s) | O(n) global evaluation can be slower than useful real actions |

**What the 12.66× does and does not include:** it includes JSON/compile/IPC overhead for the simulation-side driver request and actual OS syscalls for the real side. It **excludes** human model authoring, discovery/scanning/calibration, independent grading, and system setup. Our real FS test used a hand-authored exact model.

---

## 4. Total cost model and break-even

The mission's accounting model is:

```
Total cost = discovery + construction + simulation + inference + verification + real execution + recovery
```

For our measured FS component:

- Real direct cost ≈ `N × 27.26 µs`.
- Simulated cost ≈ `C_model + N × 2.15 µs` (plus optional independent verification/readback if external truth is required; plus recovery).
- Ignoring modeling, per-transition saving is `25.1 µs`, so the transition-level break-even is `N > C_model / 25.1 µs` (plus any setup/verification/recovery).

Examples of the arithmetic:
- If a manually authored model/compile costs 1 second, break-even is ~39,800 simulated transitions.
- If human discovery/authoring costs 60 seconds, break-even is ~2.4 million transitions.
- If it costs 1 hour, break-even is ~143 million transitions.

These are arithmetic illustrations, not measured human costs; they show that a one-off task with minutes of model construction will **not** amortize on 100–10,000 cheap actions. Phase-15's own accounting reaches the same qualitative conclusion: its F arm saved 1.31 s versus physical exploration over one 60-task sweep, while the bridge build alone was ~122 s, requiring ~94 sweeps to amortize. Its grading stage consumed about 68% of runtime.

Where simulation is genuinely cheaper:
- repeated counterfactual/branching evaluation of the same model (COW sharing, sub-µs forks);
- large sparse state spaces with few changed slots (up to 462× vs full recompute in our bench);
- workloads needing many lookahead branches/verification searches without real side effects, **provided** a correct model exists and is cheap to build.

Where simulation is more expensive:
- one-off or low-repetition tasks with human discovery/modeling;
- dense small-state workloads (100 entities × batch 100: 0.69× vs reference; not better than real reference, and still requires model authoring);
- globally coupled aggregate/invariant workloads (2.68× vs reference, 9,824 transitions/s);
- any task where independent physical verification/grading is required per experience (Phase-15 grading dominated total cost);
- environments where the model is partial: 91–99.85% wrong accepted predictions and hidden drift overhead erase any transition-speed advantage.

---

## 6. Coverage gaps and non-measurements

The following Test L items were **not independently measured** in this run and must not be read as zero or as passing:

- **CPU time** for each benchmark was not separately instrumented; reported timings are wall-clock. The `bench` binary completed 3.96 s wall; no isolated user/system split or per-stage CPU accounting was collected.
- **Warm versus cold environment construction / cache** was not re-measured end-to-end. The Rust core was recompiled per driver request in most harness measurements; Phase-15 cold/warm grounding/cache figures are archived evidence only (and their archive verifier fails baseline hashes).
- **Model inference time and tokens:** **0 tokens / 0 model calls** on all native execution paths; no local LLM was used (Test K blocked). Paid cost $0.
- **Failed execution recovery cost:** no recovery mechanism exists in the repository, so recovery cost could not be measured; only external harness regrading occurred. This is absent capability, not zero-cost recovery.
- **Real-world synchronization cost:** no continuous real-world sync adapter exists; short real FS/SQLite/Python tests include their per-operation OS/DB/subprocess cost, but not production-grade sync/receipt overhead.
- **Experience generation throughput:** measured separately in Test J/RL report on a bounded 12,000-transition corpus; not included in the core benchmark table.
- **Dependency updates beyond the supplied workloads:** global aggregate and dense batch cases expose the scaling limits; a full dependency-update parameter sweep was not run.
- **Extended soak/memory stability:** not run; Phase-15 itself marks sustained process-level control unresolved.

## 7. Performance verdict

- **Transition engine throughput/latency:** strong, consistent with the repository's architectural claims; no performance regression attributable to our evaluation (production core untouched).
- **End-to-end economic case:** **PARTIAL / CONDITIONAL**. Speedup is real for repeated simulation with a correct pre-built model; break-even for manual discovery/modeling is not demonstrated and is likely unfavorable for single sweeps. The Phase-15 narrow automatic flow reduces physical probes versus an exploration control, but its end-to-end wall/CPU time is dominated by fixture setup, grading, and environment/LLM overhead; archived archive integrity for those totals could not be verified.
- **No paid inference cost** was used; `tokens/success = 0` for native execution, matching the architecture's design.
