# Proposed Phase 23 Architecture

## Engine A — World Discovery & Simulation
Frozen Phase21 incremental constructor (bug-fixed latent-map/fast-fit), proactive root-contrast state sufficiency probes (`_interleaved_contrast_sequences`: repeated/threshold/pair patterns from root before contradiction), generic latent hypothesis library with family diversity ordering (proactive prioritizes counter/cap/mode/delay families after repeated-action conflicts), conditional-affine observed-effect synthesis (`fast_fit2`), adaptive deep BFS experiments (Phase22 adaptive), simulation strict open-loop evaluator.

## Engine B — Continuous Truth Maintenance
- `continuity` loop runs inside construction budget (no fixed reserve for configs C–I); `_run_continuous_verification` triggers on model revision/adoption and runs rule verification, adaptive deep search, and (I) relationship/invariant checks, refitting affected rules or invalidating/rolling back contradictory hypotheses.
- `TruthLedger` (H/I): versioned rule entries with content hash, evidence count, scope, assumptions, tested horizon, dependencies; promotions, counterexamples, invalidations/revocations, repair logs.
- `Certificate`/`CertifiedGate` (G/H/I): canonical model hash+scope, live verification each prediction; stale/tampered content fails closed; uncertainty flags for unresolved hidden need (H/I) with action-level quarantines.
- `AdapterMemory` hook declared for G–I/curriculum but **not integrated into frozen Phase23 runner** (honest gap; see 09/14).
- Adaptive scheduler declared (F+) but staged results show F≈D; no fixed20% reserve; construction/verification actions share same budget and are counted separately.

## Configuration mapping (as run)
A = Phase22 B bug-fixed baseline; B = Phase22 D strongest verification; C = continuous verification (rule+adaptive+state, no proactive); D = C + proactive hidden discovery (root probes + fast conditional effect synthesis + family priority); E = D + competing hypotheses (pool16, targeted experiments); F = E + scheduler flag; G = F + certificates (memory hook not integrated); H = G + uncertainty + truth ledger/invalidation; I = H + relationship/invariant/full flags. Staged evaluation: A–I on Phase23 sealed23 at budgets100/500; A,C,D,F,H,I on historical/Phase22-sealed/Phase22-fresh at budgets100/500. Results must be read as staged, not full 9×6×all-suite matrix.
