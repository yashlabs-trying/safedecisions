# 17 — Expected Impact If Solved

- **Construction success:** Phase17-Q V2 56/120 (46.7%) baseline and V3 14/36 (38.9%) could rise substantially across hidden and rule-class failures; hidden 0/20 is largest clearly addressable gap (exposed oracle 15/20 implies upper room), while representability/execution is not limiting for structured rules. No claim of solved percentage from diagnostic oracle runs; only controlled evidence.
- **Strict open-loop/trust:** strict open-loop currently 57/120 complete80 (47.5%), mean transition accuracy73.9%. Correct state+rule induction should reduce local wrong-rule first errors and false SUPPORTED coverage; still must validate on independent two/three-trajectory open-loop and 10,000-step.
- **Verification:** fixing self-attested validation and RL admission prevents false SAFE and corrupted training. It does not by itself improve accuracy, but turns unsafe silent errors into UNKNOWN/refusal, essential for deployment.
- **Memory/transfer:** Phase18 reuse lowers repeated discovery from 89.5->9.9 actions and ~4.86s->0.095s in 60-env similar-template curriculum; genuine mechanism knowledge (state abstractions/rules/applicability) could make cumulative discovery cheaper and safer when coupled with invalidation/version checks.
- **Long-horizon:** exact injected deterministic specs sustain 1000/1000; learned correct models can inherit this in Rust. Missing latent state/versioning is what breaks dynamic/hidden long horizons; solving predictive state and drift may unlock 10k-step operation (Phase17 exact 18/18x10,000 already).
- **Synthesis:** CVC5 can reduce mod error37%->~2.25% (accuracy97.75%) with abundance, but exact joint rule set <0.5%; grammar+joint search/ensembling needs work. Entity has only53.8% at250 and152/295=51.5% cvc5 UNSAT combinations, budget-sensitive.
- **Research/benchmark contribution:** controlled V2/V3 + hidden suite + exact GraphIR fidelity + mutation/verification + budget/informative diagnostics form a reproducible testbed separating representation, learnability, exploration, verification and execution.

## Expected bounds / uncertainty

- Hidden improvement is plausible but not guaranteed on all 20: exposed full latent still 15/20, so ~25% residual rule/search failure. History-based baselines fail; real latent discovery may be difficult.
- Mod/coupled purely symbolic: informative exposed samples still UNKNOWN under bounded grammar; requires grammar or synthesis innovation, not only more data.
- Stochastic V3: 5/5 stochastic synthetic trajectories returned UNKNOWN; identifiability limits remain even with better state/rule learning.
