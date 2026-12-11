# Model Amortization

## Initialization costs

| Item | Cost |
|---|---:|
| SQLite Graph IR compile (111 actions) | 1.87 ms |
| Git Graph IR compile | 0.36 ms |
| SQLite relevant fingerprint | ~0.19 ms (0.33 ms with revalidate) |
| Git relevant fingerprint | ~32 ms (subprocess-bound) |
| Local model load (shared session) | ~20 s CPU |

## Break-even

* **Git:** one avoided commit (20.5 ms) or merge (54.9 ms) repays the 0.36 ms compile
  hundreds of times. A model is worth building even for a single Git decision.
* **SQLite:** compile (1.87 ms) corresponds to ~300 native updates (6.2 µs). The model
  step is also slower than native (17.6 vs 6.2 µs), so a single-step SQLite decision
  never breaks even on CPU. Multi-step planning (where native trial-and-error is
  expensive) is the only SQLite case with a decision-quality payoff.
* **Agent suite:** each task rebuilt a model; 19 tasks × compile is negligible versus
  model inference (~30 min). The 20 s model load dominates a small session; it is
  amortized only across many tasks.

## Reuse and invalidation

* The model is reused across steps within a task (deterministic state).
* Across tasks, each fresh environment/spec is rebuilt; no cross-task model cache was
  implemented.
* Structural/semantic drift invalidates the model (without automatic rebuild).
* State drift invalidates receipts; re-observation is required.
* Freshness checks cost more than a SQLite update but less than a Git commit/merge;
  run them at policy boundaries, not per cheap action.

## Conclusion

World-model construction is cheap (sub-ms). The dominant costs are native actions
(Git) and model inference (agent), not compilation. The "zero-token simulation" claim
must not be read as zero total cost: the local model load/inference and native
validation still dominate end-to-end.
