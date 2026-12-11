# Phase 2 Recommendations (not implemented)

Only mechanisms justified by Phase 1 evidence. Do not start Phase 2 automatically.

## 1. Incremental relational invariants / aggregates

* **Problem:** SQLite model step (17.6 µs) is slower than native (6.2 µs) because
  uniqueness/FK/negative checks are O(n²)/O(n).
* **Evidence:** `benchspec_sqlite.json`, `cost_native.json`.
* **Simplest solution:** maintain exact counts (present rows per id, children per
  parent) as integer aggregates updated on insert/delete; keep a full-check fallback.
* **Benefit:** make DB models cheaper than native validation, enabling real CPU
  savings and larger schemas.
* **Risk:** incremental invariant bugs → false SAFE. Mitigate with differential tests
  against full recomputation and native oracles.
* **Evaluation:** 1M differential transitions on relational specs; fidelity re-run.
* **Removal criterion:** if the added code does not beat native on ≥2 workloads, drop.

## 2. Assumption validation + receipts + drift

* **Problem:** FK-off and stale-state experiments diverge; no receipt/freshness.
* **Evidence:** `adversarial_world.json`.
* **Simplest solution:** importer emits required environment assumptions; pre-flight
  re-reads them (PRAGMA, Git HEAD/worktree hash) and refuses/UNKNOWN on mismatch.
  Receipt binds model hash, state digest, action digest, scope, expiry.
* **Benefit:** prevents acting on stale/incorrectly configured environments.
* **Risk:** TOCTOU remains; receipts reduce but do not eliminate races.
* **Evaluation:** replay the adversarial cases; expect UNKNOWN, not divergent SAFE.
* **Removal criterion:** if revalidation cannot be done cheaply/reliably for a domain,
  mark that domain NO GO rather than shipping.

## 3. Generalize deterministic importers

* **Problem:** one SQLite schema pattern; one Git shape.
* **Evidence:** `SQLITE_QUALIFICATION.md`, `GIT_QUALIFICATION.md`.
* **Simplest solution:** a declarative supported-feature table (columns/types/FKs/
  triggers) driven by PRAGMA/Batfish-like normalization; reject/UNKNOWN unsupported.
* **Benefit:** broader coverage without an LLM.
* **Risk:** scope creep; each feature needs a native test oracle.
* **Evaluation:** held-out schemas/repos, fidelity ≥99% on supported transitions.
* **Removal criterion:** any feature without native tests is removed.

## 4. Discrepancy-driven refinement (CEGAR-lite)

* **Problem:** Phase 1 stops at discrepancy records.
* **Evidence:** four real defects found by native comparison.
* **Simplest solution:** cluster discrepancy records, propose a guarded effect/precondition
  edit, require human/native validation, never auto-promote to safety-critical rules.
* **Benefit:** reduces manual modeling effort with evidence.
* **Risk:** overfitting; automatic promotion is forbidden.
* **Evaluation:** held-out transitions before/after refinement.
* **Removal criterion:** if it cannot beat manual/deterministic fixes on held-out data.

## 5. Real-agent evaluation on expensive-action tasks

* **Problem:** prior agent study used cheap synthetic tasks; Git shows a positive cost
  case (commit/merge 20–55 ms vs 0.55 µs model step).
* **Evidence:** `COST_AND_AMORTIZATION.md`.
* **Simplest solution:** 20–30 Git tasks with a local model, measure native executions
  avoided and unsafe plans blocked, not just tokens.
* **Benefit:** tests the actual product hypothesis where economics favour it.
* **Risk:** small-model quality; use the deterministic planner as a control.
* **Removal criterion:** if agents do not improve decision outcomes, do not ship an
  agent integration.

## 6. Parallel root search

* **Problem:** single-threaded search; currently not a measured bottleneck (≤34 states).
* **Evidence:** `plan_stats.json`.
* **Simplest solution:** deterministic root-level fan-out with ordered result merge.
* **Benefit:** only if larger horizons make search latency material.
* **Removal criterion:** if latency is not a bottleneck in real tasks, do not build it.

## Explicitly not recommended yet

* LLM-assisted compiler (no evidence; optional experiment only).
* Action-model learning for schema-available domains (dominated).
* Multi-axis IR/graph database (encoding suffices; cost is the issue, not expressiveness).
* FoundationDB/Sieve/Vidur/CEGAR full integrations (out of scope; too heavy).
