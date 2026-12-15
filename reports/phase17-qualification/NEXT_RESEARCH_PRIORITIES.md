# Next Architecture Decision and Research Priorities

Based strictly on independent V2 failures:

## OHCAM-inspired architecture (unfamiliar action-model discovery / hypothesis-space expansion)

- **Existing equivalents:** bounded HypothesisManager for activation candidates; alternatives retained in learner; active disagreement probes; no general history/hidden-state hypotheses; no learned value-model abstraction.
- **Missing:** latent-state/history abstractions (hidden_latent 0/20), model-class expansion beyond a fixed AST grammar (mod/squares/relational), hypothesis search over hidden causal effects.
- **Measured failures addressed:** FQ-01 hidden latent, FQ-02 mod/nonlinear, FQ-03 coupled/multi-entity, FQ-06 dynamic change, hidden-shared composition 0/2.
- **Overhead:** hypothesize/update bounded hypotheses per target; needs compact state abstraction; can reuse Phase17 active probe budget and HypothesisManager; expected CPU overhead bounded if candidate cap maintained.
- **Smallest integration experiment:** add a small latent-counter/FSM hypothesis family plus OHCAM-style observation-history features to discovery on 20 hidden V2 envs; test active probes distinguish hypotheses and verify held-out 80-step accuracy; compare against current 0/20. **Justified: YES (high priority, original research).**

## Popper + Stitch-inspired architecture (executable rule induction, reusable adapters)

- **Existing equivalents:** deterministic AST synthesis + counterexample-driven probing (Popper-like), bounded rule primitives; no Stitch-style observation-guided program synthesis/scalability/caching; no persistent adapter library integration.
- **Missing:** scalable inductive search over richer program space, entity/parameter lifting, general reusable adapter creation/promotion, performance for multi-entity/nonlinear/complex software.
- **Measured failures addressed:** FQ-02/03/04 representation/search scalability; 3 timeouts + 46 compile-not-fidelity cases; memory curriculum no reuse.
- **Overhead:** search cost; mitigate with typed grammar, incremental evidence, candidate caching, bounded complexity/timeouts; can be CPU-first.
- **Smallest meaningful experiment:** extend expression grammar with mod/square/relational/entity-indexed templates and add observation-guided bottom-up synthesis on 30 V2 unseen/entity/SQLite worlds; target ≥80% construction and measure overhead. **Justified: YES, but avoid duplicate engine—extend Phase17 AST/Synthesizer and reuse Rust Graph IR compiler.**

## CEGAR + Kani-inspired architecture (abstraction refinement + bounded verification)

- **Existing equivalents:** Graph IR compile + Rust verifier for plans, per-step validation/CEGIS, counterexample repair, QualifiedSimulator; no automated abstraction-refinement loop for hidden state; no bounded long-horizon verification integrated into discovery; validation flag is heuristic.
- **Missing:** abstraction refinements driven by counterexamples (visible→latent), coverage-aware rule validation, bounded horizon verification of learned rules against evidence/unmodeled mechanisms.
- **Measured failures addressed:** false SAFE validated-corrupted 100%; hidden accepted 16.8% silent; long-horizon late errors; dynamic drift no auto correction; planner/economics verification costs.
- **Overhead:** bounded state/model checking; can reuse Rust core and existing search; need resource caps.
- **Smallest experiment:** add counterexample-triggered abstraction refinement (add latent variable when same visible feature has conflicting outcomes) on 20 hidden envs; bounded verification of 80-step trajectory invariants/known rules; expected hidden 0/20 improvement. **Justified: YES, especially verification/refinement; do not replace Rust core.**

## Two-memory architecture (permanent validated mechanisms vs adaptive knowledge)

- **Existing equivalents:** EvidenceStore per run, RuleLibrary/Mechanism/transfer prototypes, DriftMonitor invalidation; **not connected** to automatic discovery; no persistent memory.
- **Missing:** durable permanent adapter/mechanism store, adaptive per-environment knowledge, promotion gate, dependency invalidation across runs, curriculum warm-start.
- **Measured failures addressed:** memory curriculum no improvement 0.973×; automatic knowledge accumulation FAIL; transfer not integrated; repeated cold starts; RL admission/invalidation needs durable provenance.
- **Overhead:** persistence/indexing modest; promotion verification cost should amortize over repeated environments; semantic version store.
- **Smallest experiment:** wrap discover_environment with a persistent Library: after constructing validated rules, promote mechanism records; on next similar env run applicability/transfer validation first and measure observation reduction on 30-env curriculum. **Justified: YES; highest immediate API V1 impact and conventional engineering + qualified promotion.**

## Priority order

1. Two-memory persistent library + promotion/invalidation (engineering + transfer qualification) — directly addresses API accumulation and cost.
2. CEGAR/verification coverage + mandatory independent verifier in RL/SAFE boundary — fixes catastrophic false SAFE/RL trust gaps.
3. Hidden latent abstraction + OHCAM-style hypothesis expansion — addresses 0/20 hidden and partial observation.
4. Richer Popper/Stitch-style compact program induction + entity lifting/scaling — addresses nonlinear/modular/relational SQLite and multi-entity failures.
5. Performance engineering (git/coupled timeouts, caching, valid-action planner) and broader benchmark qualification.
