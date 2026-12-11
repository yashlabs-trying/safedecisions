# Feature Survival Ledger (Phase 2)

| Feature | Problem | Simplest alternative | Evidence | Cost | Decision |
|---|---|---|---|---|---|
| Relevant-state fingerprints | Stale state/time-of-check | Re-read whole env | 11/11 drift detected, 0 missed | 0.33 ms SQLite; 32 ms Git | **KEEP** |
| Drift classification | Different responses to state/schema/semantic/policy change | Single boolean stale | classification tests pass | same as fingerprint | **KEEP** |
| Selective relevance (tables/files) | Unnecessary invalidation | Full-state fingerprint | 2/2 unrelated changes did not invalidate | same | **KEEP WITH RESTRICTIONS** (declared relevance scope) |
| Verification receipts | Verification reused under changed state/model/action | Re-verify every time | stale/tampered/cross-state refused | ~KB JSON; <1 ms revalidation | **KEEP** (local integrity, not auth) |
| Execution guard | Acting on invalid/stale receipt | Revalidate manually | valid executed; stale/tampered refused | SQLite 0.33 ms; Git 32 ms; Git non-atomic | **KEEP WITH RESTRICTIONS** (only high-consequence ops; document race) |
| SQLite atomic guard | Concurrent write between check and execute | Plain transaction | writer blocked (test) | 0.33 ms | **KEEP** (single-connection scope) |
| Git non-atomic guard | No atomic check+commit | Native ref CAS (not implemented) | 32 ms overhead; race documented | high | **RESTRICT / DEFER atomicity** |
| Multi-fidelity router | Choose cheapest sufficient fidelity | Always model | cost model: Git model 2× cheaper verify; SQLite compile dominates | script only | **KEEP AS POLICY** (not subsystem) |
| Advisor mode (D) | Give more info to model | Verifier only | +43% tokens, no success gain | high token cost | **REMOVE/SIMPLIFY** |
| Verifier mode (C) | Prevent invalid native attempts | Native constraints | native ops -44%, success same, tokens +4% | low | **KEEP WITH RESTRICTIONS** (success not improved) |
| Deterministic planner (F) | Solve structured tasks without LLM | Agent alone | 16/19 vs 8/19, 0 tokens, native -60% | tiny | **KEEP** |
| Task-specific abstraction | Reduce irrelevant state | Full model | max 34 states; compile dominates | would add soundness risk | **DEFER** (not implemented) |
| Parallel search | Search latency | Single thread | ≤34 states; inference dominates | unknown | **DEFER** |
| Receipts in every agent step | Freshness per action | Verify plan once | guard 0.33–32 ms per step is too costly | high | **REJECT per-step; plan-level only** |
| LLM-assisted compiler | Auto-modeling | Deterministic importers | no evidence; weak local model | high | **DEFER/BLOCKED** |
| Action-model learner | Missing schema | Deterministic importers | Phase 1: dominated | high | **DEFER/REMOVE** (unchanged) |
| Extra domains (K8s/Terraform/IAM) | Coverage | Two qualified domains | no local justification | high | **REJECT for Phase 2** |
| HTTP/MCP/agent framework | Integration | CLI + Python harness | one harness sufficient | high | **REJECT** |
| Dashboard/billing/auth | Product surface | none | out of scope | — | **REJECT** |

## Net

Retained: fingerprints, drift classification, receipts, guarded execution
(restricted), router policy, verifier mode, deterministic planner, agent harness as a
validation tool. Removed/rejected: advisor, per-step guards, abstraction, parallel
search, LLM compilation, extra domains, frameworks.
