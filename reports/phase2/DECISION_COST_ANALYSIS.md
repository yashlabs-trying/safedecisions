# Decision Cost Analysis

## End-to-end agent costs (19 tasks, local CPU)

| Condition | Success | Wall s | s/success | Native ops | Native/success | Tokens/success |
|---|---:|---:|---:|---:|---:|---:|
| A native | 8 | 427 | 53.4 | 63 | 7.9 | 1,959 |
| B guardrails | 7 | 401 | **57.3** | 105 | 15.0 | 2,373 |
| C verifier | 8 | 382 | **47.7** | **35** | **4.4** | 2,033 |
| D advisor | 8 | 579 | 72.4 | 35 | 4.4 | 2,798 |
| F planner | **16** | ~1 | **~0.06** | 25 | **1.6** | **0** |

Model load (~20 s) excluded; it is shared across tasks. All times are wall clock on
4 CPU threads; CPU-seconds are higher than wall time (PyTorch uses multiple threads).
No monetary cost is assigned to local CPU time.

## What each component contributes

* **Verifier (C):** 44% fewer native operations, 10% lower wall time than A, same
  success. It rejects 28 UNSAFE/UNKNOWN actions and prevents 25 invalid native
  attempts. It is the only retained agent-side simulation component with a measured
  benefit.
* **Advisor (D):** +43% tokens, +52% wall time, no success gain. Removed.
* **Planner (F):** 2× success, 60% fewer native ops, zero tokens, ~1000× lower wall
  time (the model inference dominates A–D).
* **Receipts/guards:** per-action SQLite guard costs 0.33 ms (53× a 6.2 µs update);
  Git guard costs 32 ms (0.6–1.6× commit/merge). They were not applied per agent step.
  They are retained for high-consequence pre-execution checks, not cheap actions.

## Cost per verified success

If "verified" means the chosen action/plan was checked before execution:

* C: 35 native ops / 8 = 4.4 native ops per success, 2,033 tokens, 47.7 s.
* A: 7.9 native ops, 1,959 tokens, 53.4 s, but invalid attempts are not verified.
* F: 1.6 native ops, 0 tokens, ~0.06 s, all plans verified.

C's success is not higher, so the verifier's value is waste/safety, not success.
F shows that deterministic decision intelligence is far cheaper than LLM inference
for these structured tasks.

## Costs not fully measured

* Peak memory during inference (WSL2 memory not instrumented per condition).
* CPU-seconds per condition (wall time reported).
* Model loading amortization across a production session.
* Network/storage costs (none in disposable local envs).
