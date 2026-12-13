# Controlled rollout interface

**CONDITIONAL GO for trusted simulated batches.** No model, external environment, training job, inference call or Prime dependency was added.

Use the Rust Session directly per worker. Compile one immutable Program, construct a fresh session with a deadline, cancellation flag and finite work budget, and call reset, observe, available, fork, step and verify. A Prediction carries the modeled reward, cost, goal, termination, invariant results, action, before/after hashes and model metadata. The session commits a successful step only. Optional set_replay_cache(true) applies to all sibling forks. replay_counts separates duplicate calls from fresh evaluations. Use an external monotonic clock for timing. For reset to a new observation generation, build a new context.

For trusted Python callers the existing examples/trajectory.rs interface accepts a version-one request on stdin. The Rust boundary independently recomputes every step of the prefix and alternatives. See ../phase10/CHEAPRL_INTERFACE.md for the envelope. scripts/phase11_batch.py exercises the built executable on the health fixture. Preserve the exact input, model and executable digests with the action list. Hashes are diagnostics rather than replay proofs. Never reward an error or an uncertain trajectory as a verified outcome.

| Alternatives | Cold wall median ms | CPU median ms | Output bytes |
|---|---:|---:|---:|
| One |3.027|3.505|855|
| Four |3.121|3.603|1908|
| 64 |5.314|5.882|22713|

Twenty batches per size including Python serialization, process launch, Rust validation, replay and Python result checks. All 20 invalid requests returned UNKNOWN without alternatives. A single verified two-step trajectory cost about 3.505 CPU ms through this interface. Four distinct alternatives after a shared prefix took about 0.90 CPU ms each including shared setup. The 64-way batch repeats the same four alternatives. Do not count those as 64 distinct experiences. WSL binary placement differs from the earlier Phase 10 bridge, so there is no cross-phase IPC speedup claim.

## Prime compatibility study

[Prime Intellect's environment guide](https://docs.primeintellect.ai/verifiers/building-environments) describes task sets, per-task lifecycle hooks, tool execution boundaries and separate scoring. A future Python adapter can assign one bounded episode per task, expose only observed slots and permitted model actions, keep a private replay record, and perform scoring on the evaluator or an isolated grader. Treat the agent's reported reward and action eligibility as untrusted. Reject stale model versions and replay a submitted sequence with an independent verifier before accepting a score.

[Prime-RL](https://github.com/PrimeIntellect-ai/prime-rl) uses asynchronous rollouts with Verifiers integration. Keep mutable contexts worker-local and serialize evidence across worker boundaries. An adapter would need rollout cancellation, versioned task packaging and explicit handling of unsupported outcomes. The current synchronous batch executable is independently usable. No Prime runtime, remote grader, training convergence or end-to-end compatibility was tested.
