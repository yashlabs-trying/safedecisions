# Model Fidelity and Drift

## Status: NOT IMPLEMENTED (BLOCKED)

This milestone builds a **mathematically explicit simulator**, not a validated
digital twin. The following are absent:

* deterministic importers (Kubernetes, OpenAPI, Terraform, SQL, IAM),
* observation ingestion from any real system,
* predicted-vs-observed comparison,
* drift detection and selective receipt invalidation,
* uncertainty/unknown values inside expressions,
* automated LLM-assisted structural compilation.

No real production system was read or modified. No fidelity metric is claimed.

## Why this matters

A correct simulator over an incomplete model can give confidently wrong real-world
predictions. The engine never conflates the two: `SAFE` is scoped to the modeled
state, horizon, and action set. It is **not** a statement about the world.

## Designed fidelity loop (not built)

```
predicted = simulate(model_version, observed_state_at_t, action)
observed  = read_real_state(t+1)
diff      = classify(predicted, observed)
```

Discrepancy classes to support: missing entity, incorrect relationship, incorrect
action effect, unexpected external event, incorrect resource estimate, stale state,
nondeterministic behavior, unsupported operation.

Rules:
* A drift signal **invalidates** affected verification receipts and marks affected
  rules/states uncertain.
* Decisions that depend on drifted evidence return `UNKNOWN`.
* Observed correlations must **not** silently rewrite safety-critical rules; a
  recompile plus review is required.
* Partial/selective invalidation is allowed only when the dependency graph proves the
  unaffected subgraph is independent.

## Provenance support that *does* exist

Variables and rules can carry `provenance` and `unmodeled`. `compile --json` exposes
them, and any model with an unmodeled element cannot produce `SAFE` for exhaustive
scopes. This is a conservative first step toward fidelity-aware verification, not a
substitute for it.

## Evidence gathered

* Upstream RDDL benchmark reproduction confirms our understanding of one external
  simulator, not of any real enterprise system.
* The 100 generated tasks are internally consistent by construction; they provide no
  evidence of real-world predictive accuracy.
* The Qwen model was used as a *decision agent*, not as a model-fidelity oracle; its
  transition predictions were not used or validated.

## Gate

**Gate G (real-world fidelity): NO GO / BLOCKED.** There is no modeled domain with
independently observed behavior, no drift detection, and no importer. Unmodeled
actions correctly return `UNKNOWN`, which is necessary but not sufficient.
