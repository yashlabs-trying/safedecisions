# 18 — Original Research Directions

1. **Predictive-state discovery / latent-state abstraction for symbolic world models**
   - Learn compact latent variables and filters from interaction so next observable/reward is Markov; handle counters/modes/permissions/cooldowns. Compare history features (fail) vs learned latent state; connect to RALib finite-register ideas but extend to arithmetic/structured registers and output-symbol bridges.
   - Evaluate automatic latent construction on hidden20/V2 beyond oracle full-state exposure.

2. **Joint grammar discovery + rule synthesis with conflict-driven search**
   - Current bounded grammar returns UNKNOWN for mod/coupled even at1800 informative samples; cvc5 cegis improves accuracy but exact joint5/5 fails. Research: expand/hypothesis grammar via modular/relational/register templates, joint constraint solving for multiple rules, counterexample-guided grammar refinement, unsat-core-guided rule pruning, ensemble CVC5+column+expression synthesis, calibrated confidence.

3. **Identifiability-aware active experimentation**
   - Estimate which state conditions/transitions are unobserved or contradictory; choose actions to disambiguate (rare configurations, conflicting state-action pairs); stop early when unidentifiable and return UNKNOWN. Test on sqlite/threshold/delayed/entity/mod/coupled budgets and first-error coverage.

4. **Executable rule verification and certificate semantics**
   - Content-addressed AST/evidence/scope certificates, condition-level coverage and out-of-distribution detection, independent reality verification for SAFE/RL, version/dependency drift invalidation. Define formal contract distinguishing model-consistency, evidence-support and reality-fidelity.

5. **Two-memory / reusable mechanism knowledge with safe transfer**
   - Normalized interface/schema memory + parameterized executable rule library with applicability preconditions and counterexample validation; benchmark same-family vs interface-similar-buggy vs changed mechanisms; integrate invalidation into discovery and measure exploration savings and negative transfer. Learn what abstraction level transfers (not raw Stitch syntactic compression1.647x with no observation gain).

6. **Dynamic/versioned environments and long-horizon drift**
   - Detect mechanism updates from sparse contradictions; maintain versioned state/model; revalidate evidence; separate temporal state (latent) from structural change (drift). Test trigger_rebind/dynamic hidden/drift.

7. **Stochastic/partially observable identifiability**
   - Distinguish aleatoric stochasticity, hidden latent state, and unmodeled structure; calibrated UNKNOWN/confidence under observational equivalence. V3 5/5 stochastic returns UNKNOWN is a clue for probabilistic/uncertainty research rather than deterministic rule fitting.

Priority ordering for a next research program: (1) predictive latent state + (3) active identification; then (2) grammar/joint synthesis; (5) two-memory after capability; (4) verification as parallel safety requirement; (6) drift; (7) stochastic testbed.
