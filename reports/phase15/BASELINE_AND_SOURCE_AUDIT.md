# Baseline at 61833cf

The [inventory](raw/baseline_hashes.json) binds Phase 14 source, reports, failure atlas, grader outputs, timings and raw trajectories by SHA-256. [baseline.py](../../experimental/phase15/baseline.py) ran the unmodified historical P control and the Phase 14 F and G paths on newly constructed fixtures before adding automatic modeling. The other historic model results are arithmetic checks against archived receipts, not new inference.

| Replay | Verified | Probes | Transitions | Wall per success |
|---|---:|---:|---:|---:|
| Phase 13 direct arithmetic |63/63|0|n/a|see raw trials|
| Phase 14 pruned F |48/60|12|139|26.41 ms|
| Phase 14 exhaustive G |48/60|12|312|29.67 ms|

All 48 eligible fixtures passed (Wilson 95% 92.59–100%). The archived F total of 1.569544 seconds divided by 48 is 0.032699 seconds. It includes all 60 trials, including refusals, from application construction, snapshot and validation through choice, preflight, mutation, grading and cleanup. It excludes the initial launch, server residency, checkpoint logging and offline aggregation. The selection portion was only 12.3 ms across that study. The dominant cost was artifact grading. No model call occurred on F. A's 18 and E's 48 archived successes describe the previous experiment only.

The [historical results](raw/baseline.jsonl) retain full receipts. The old control knows the patch vocabulary, capability, declared weights and candidate orderings. The new workflow starts with no such menu. Replay preservation and new-model comparisons are separate experiments.
