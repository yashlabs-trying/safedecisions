# Final Adoption Verdict

## Decision

| Mechanism | Verdict | Scope |
|---|---|---|
| **B — Aggressive rule falsification** | **Adopt experimentally for sparse-budget discovery; do not deploy as production-ready yet** | Shows the only clear positive marginal effect: at 10/25 actions it improves held-out accuracy, open-loop accuracy, hallucination, and construction success (dev 0→2 at 10; overall 4→8 at 25; holdout 1→2 at 25); at 100 actions it uses fewer real actions for equal overall success and higher held-out accuracy. Improvements are not uniform (B=50 regressions on `produce`/`craft`) and high-budget construction success is not improved. |
| **C — B + cross-rule interrogation** | **Do not adopt as a construction improvement; retain as an optional diagnostic/safety detector** | Detects hidden-state insufficiency better (all 6 hidden envs at B=100 overall; 3/3 held-out vs B 2/3 and A 1/3) and lowers hallucination on hidden envs, but costs budget, lowers useful coverage, lowers accuracy vs B at every budget, and does not improve success. |
| **D — C + whole-environment adversarial testing** | **Do not adopt now** | Highest contradiction detection (220 events) and slightly higher precision/accepted accuracy at B=100, but no construction-success gain, loses one held-out success (`grid`) and one overall success at B=100, costs the most CPU/actions, and still cannot discover latent state. |
| Missing latent-state discovery | **Not achieved by any configuration** | `hidden_state_discovered = 0`; hidden construction 0 at every budget/config. Cross-rule/multi-context testing is a detector, not a state-induction method. |

## Why not a stronger adoption claim

- The benchmark has 24 environments (12 held-out); effects are noisy per environment. B's high-budget holdout construction success is identical to A (8/12); gains are concentrated at 10–25 actions and 100-action accuracy/actions, with negative outliers (`craft`, `produce`).
- The score is not inflated by refusal: primary success requires exact useful coverage, `all_refusal = 0` for B/C/D, `correct_rules_incorrectly_rejected = 0`, and C/D's lower hallucination comes with lower coverage and no success gain. B avoids blanket refusal and has better sparse-budget performance, but it can still emit confident wrong rules when they fit finite evidence.
- B's benefit mainly comes from **counterexample evidence changing synthesis**, not from gating: only 6 B action-rule instances were gated across all 96 runs while 179 contradictions were found. C/D gate more and detect hidden insufficiency, but do not solve the underlying representation or synthesis problems.

## Conditions before any production adoption

1. **Add positive-coverage and model-version selection to B.** Require accepted-rule coverage and positive composition evidence; retain previous model versions and accept a re-synthesized model only if independent probe/held-out score improves. This directly addresses the `craft` (`build=false`) and `produce` (`smelt` constant overwrite) regressions.
2. **Validate reward and termination components, not just action rules.** D's `grid` failure was a wrong reward formula with all action rules exact; `SURVIVED` action status did not catch it. Gate or flag uncertain reward/termination and check them with independent real trajectories.
3. **Keep C's cross-rule multi-context detector as an UNKNOWN/safety trigger, not as success.** It detected hidden insufficiency in 6/6 hidden envs at B=100; use it to abstain/flag rather than claim construction. Its coverage reduction (hidden holdout 66.7% A →59.4% C/D at B=100) and delay-case accuracy drop must be part of the contract.
4. **Do not equate stress-test contradictions with improved knowledge.** D's 99 whole-env contradictions did not select better models; need a learning/selection loop that converts contradictions into robust rule updates rather than re-fitting to skewed evidence.
5. **Undertake latent predictive-state induction as a separate research task.** Hidden construction remains 0/6 overall and 0/3 held-out at budget 100 for every configuration; this is outside what aggressive falsification, cross-rule probing or whole-environment stress alone can fix.

## Recommended next experiment (narrow, not a broad research program)

- Keep B's aggressive falsification but add a tracker of positive rule/state coverage and a model-version tournament with rollback; test on the same frozen 24-env benchmark (plus held-out extension) with focus on 10–25 action success and the `craft`/`produce` regressions.
- Keep C's multi-context detector as a gate that emits UNKNOWN for hidden context without spending the entire budget on it; measure coverage/hallucination separately.
- Add reward/termination falsification alongside action falsification; verify whether D's `grid` reward regression disappears.
- Only after those fixes consider latent-state discovery; current evidence shows no configuration solves hidden latent mechanisms.

## Provenance

Frozen commit `9733750`; baseline `c80d505`; Phase 19 audit `5704101`. Raw 384-run evidence in `raw/phase20_results.json`, summaries in `raw/phase20_summaries.json`, hashes in `raw/freeze.json`, traces in `traces/`. Production unchanged; commit locally only; no push performed.
