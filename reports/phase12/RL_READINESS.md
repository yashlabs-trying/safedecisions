# Rollout boundary

Use runtime.ingest, runtime.acquire, discovery.Store, runtime.Runtime and interface.Episode in a trusted local worker. Build the Rust example first. This small example needs no model inference or probe access.

```python
from runtime import ingest, Runtime
from interface import Episode
model, facts = ingest({
    "schema": {"name":"stock","version":1,"partial":False,
               "fields":{"free":4},
               "actions":{"take":{"effects":["free-1"]}}},
    "documentation":"Inventory is measured in whole units."
})
session = Episode(model, (3,), {"free":2}, Runtime(model))
branch = session.fork()
row = branch.step("take")
assert row["training_reward"] is None
assert session.observe() == (3,)
assert not row["trajectory_verified"]
```

The API exposes reset, borrowed logical state through observe, action names with evidence status through available, independent branches, model fingerprints, forecast source, elapsed nanoseconds, state deltas via before and after, and export. The caller can pass calibrated bins to Runtime. Missing calibration stays unknown. A stale revision forces reset. A rollout that crosses any uncertain step stays uncertain even if later predictions are supported. Default export refuses uncertain trajectories. Explicit diagnostic export preserves labels.

A goal-conditioned modeled reward is separate from an externally validated reward. Only the trusted grading side may call verified_reward after independently replaying the sequence and comparing the final observation. The helper checks final readback and a trajectory flag. It is not a cryptographic receipt and cannot protect against a malicious caller that fabricates a record. The host must own the trace. A reported success cannot bypass an action policy.

For a future [Verifiers task](https://docs.primeintellect.ai/verifiers/building-environments), isolate the task tool from grading, permit only grounded actions, pin the model generation at setup, and keep the grader's reference private. Export immutable traces per rollout and keep partial observations out of verified training batches. For [Prime-RL](https://github.com/PrimeIntellect-ai/prime-rl), associate asynchronous samples with worker, schema, policy and model revisions and reject stale labels. These are proposed integration boundaries. No remote runtime, actual training or improvement in learning efficiency was tested.
