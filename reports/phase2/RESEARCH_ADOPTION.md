# Research Adoption (Phase 2)

Read-only research sources are pinned in `reports/phase1/RESEARCH_ADOPTION_MATRIX.md`.
Phase 2 focused only on mechanisms needed for freshness, receipts, and real agents.

| Technique | Problem in SafeDecisions | Smallest usable mechanism | Cost | Decision |
|---|---|---|---|---|
| Batfish configuration snapshots + differential change analysis | State/model may be stale; predicted vs actual divergence | Decision-relevant SHA-256 fingerprints + sub-digests (schema/rows/refs/index/worktree/policy) and classification | SQLite 0.33 ms; Git 32 ms per fingerprint (subprocess cost) | **ADOPT (concept)** |
| Cedar schema/assumption validation + differential tests | Unsafe use of a model outside its assumptions | Validate schema/FK/triggers; bind assumptions in receipts; differential native tests | Build-time; no hot path | **ADOPT (concept)** |
| FoundationDB deterministic replay/fault injection | No replay/fault tests for real systems | Deterministic receipts; disposable native environments | Low for local tasks | **PARTIAL: replay via receipts; fault injection DEFER** |
| CEGAR counterexample-guided refinement | No automatic model repair | Structured discrepancy records (`predicted/native/match`) only | Low | **DEFER (Phase 3); no refined model auto-promotion** |
| Sieve controlled failures/traces | No production failure injection | Adversarial native tests; drift tests | Low | **DEFER** |
| Vidur calibrated performance models | No GPU/inference performance model | None (no GPU workload) | — | **REJECT for this phase** |
| Agent2World model construction/testing | No autonomous modeling | Native-oracle validation + discrepancy records | Low | **REJECT synthesis; ADOPT validation principle** |
| WorldCoder executable model + BFS/MCTS | No real-agent planning evaluation | Existing BFS/UCS + deterministic planner mode | Already present | **ADOPT planning baseline (F)** |

## Implemented vs rejected

Implemented (optional Python, not linked into Rust):
* relevant-state fingerprints and drift classification,
* verification receipts bound to engine/model/state/action/policy/scope,
* revalidation and guarded SQLite/Git execution,
* a cost-based fidelity policy and a real-agent harness.

Not implemented: LLM model synthesis, CEGAR refinement, fault injection, distributed
replay, calibrated performance models, new frameworks.

## Key finding

The cheap mechanisms (fingerprints + receipts + native differential tests) exposed
real defects and stale-state failures. The expensive research mechanisms were not
needed to answer the Phase 2 question, and implementing them would violate the
complexity budget.
