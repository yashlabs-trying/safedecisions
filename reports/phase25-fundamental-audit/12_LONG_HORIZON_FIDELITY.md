# Long-Horizon Fidelity Audit
## Gap between short and long horizons (raw recomputation)
| Suite/config | Complete80 | Complete1000 | Median first failure step (all envs failing) | Envs with wrong emissions | Median wrong emissions among affected | Max wrong |
|---|---:|---:|---:|---:|---:|---:|
| Historical A | 38 | 22 | 14 | 74 | 98 | 996 |
| Historical D | 38 | 24 | 12 | 72 | 81 | 996 |
| Fresh A | 23 | 14 | 4 | 66 | 329 | 993 |
| Fresh D | 37 | 28 | 3 | 52 | 294 | 993 |
| Fresh E | 37 | 23 | 6 | 59 | 617 | 993 |
Genuine hidden strict1000: historical A/D7/75, E/I4/75; fresh A/D6/60, E1/60, I0/60. Historical E horizon audit: complete80=44, complete1000=21, median first failure=19, envs with wrong emissions=76, median wrong among affected=82. Complete1000 includes controls/ambiguous/proxy completions; hidden strict is the relevant metric. Fresh D's +14 complete1000 over A are entirely math-dynamic observable controls; hidden strict unchanged.

## Causal classification
- **A. Incorrect world construction from beginning (dominant):** 15/21 validated-latent fresh D false approvals fail by step8–53 (median16); 86.5% of fresh accepted-wrong from missing hidden/proxy; model is wrong from outset/unexercised hidden states, not numerical drift. Fresh D genuine80=6 and strict1000=6: its genuine 80-step successes happen to survive to1000; its 54 failures already fail at80. Fresh E genuine80=6 but strict1000=1 (5 lost between80 and1000); historical D genuine80=12, strict1000=7 (5 lost). This shows long-horizon loss arises both from failing to be genuine at80 (dominant) and from genuine-80 models that overfit/fail boundaries by1000 (E/historical).
- **B. Correct construction but incorrect initial state:** likely contributes in some strict failures but not isolated in raw; full-state oracle improves accuracy to71.7% but complete80 only2/6; no separate initial-only intervention available.
- **C. Incomplete hidden activates later:** common in wrong proxies (median first divergence16; full-state exposure boosts accuracy). Some coupled/two-indep models pass80 then fail1000 due hidden state transitions/edges.
- **D. Numerical accumulation:** SafeDecisions discrete exact evaluator has no floating integration; Spatial bridge snaps integer coefficients and exact-checks observed transitions; no evidence numerical error dominates SafeDecisions failures. Spatial IR reproduction's numerical/tolerance issues are separate.
- **E. Incorrect composition:** hybrid E adds more parameter/update errors; 40 environments in fresh D wrong proxies; permissions/queue proxies; dual wrong agreement.
- **F. State compression information loss:** latent templates compress state into limited vars/caps/initial ranges; state_alias/composed/queue/FSM missing; PSR features bounded; likely contributes but overlaps A.
- **G. Environmental drift:** static benchmarks, no drift; one stochastic/ambiguous group handled separately.
- **H. Insufficient uncertainty handling:** wrong proxies are emitted with full coverage; H/I abstain heuristically but no calibrated uncertainty; cert valid on false approvals.

## Controlled fidelity experiments (what ran/not)
- **Exact reference model:** by definition white-box world step gives100% (not learner); no autonomous discovery achieves it.
- **Learned model with correct initial conditions / correct hidden transitions / correct observable rules:** NOT run as separate per-component corrected simulation modes in Phase25 (source only supports strict open-loop; no event/periodic correction mode); mark UNPROVEN. Oracle full-state/extra-budget evidence (Phase24/25) substitutes partially but mixes interventions.
- **Periodic correction mode:** does not exist in Phase25; no corrected simulation results. 10,000-step SafeDecisions horizon was not run; only Spatial IR own synthetic 4/4 exact +3/3 clean learned reached10k. Long-horizon fidelity is **primarily a consequence of incorrect/under-validated discovery**, not an independent numerical engineering problem in SafeDecisions; remaining engineering piece is lack of independent correction/evaluation modes.
