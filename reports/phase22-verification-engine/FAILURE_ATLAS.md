# Failure Atlas

## Key failures and responsibility

| Failure class | Examples (fresh / sealed / historical) | Primary cause | Which layer detects/fixes? | Outcome |
|---|---|---|---|---|
| Monotonic hidden counters | fresh `f_mono_*` 0/4; historical `p21_cnt_dev_bonus`, `cnt_ho_phase` | State trigger misses monotonic aliasing; observed effect threshold synthesis outside fast grammar/evidence | State verification detects need late (action405); E/F flag uncertainty but no discovery; rule verification can't fit thresholded effect with current fast fitter | Discovery fails; E/F abstain/uncertain; C/D emit wrong visible model |
| Hidden counter reset-to-nonzero / other counters | fresh `f_cnt_ho_d`; historical `cnt_ho_balance` | Representation mismatch (reset to nonzero not in template); compute/validation | Audit: nonzero reset outside library; B/D fail; no fix in Phase22 | Fail |
| Interacting latent / novel composition | fresh `f_inter_ho_c/d` (mode+counter, flag+delay), sealed novel compositions | Missing combined hypothesis family; bug fixed B improves fresh interacting 1→3 but mode+count/flag+delay fail | B bug fix recovers flags; no template/family for combined; verification reserve/uncertainty can reduce | Partial: fresh interacting B 3/4, others fail |
| Delayed effects | fresh fdelay4 outside library; D/E verification reserve reduces delayed successes (B2/3→D/E1/3 historical? fresh) | Representation K/delay limit; verification rollback overfitting/loss of budget | Rule verification fixes delay value proxies historical; fresh reserve hurts | Partial |
| Deep/wrong proxies | historical `flag_dev_gate`, `prev_ho_pair`, `mode_dev_gate`, `mode_ho_four`, `delay_double/burst`, `mod_ho_accum5`; fresh `f_deep_*` solved both B and D | Short-horizon equivalence/proxy; B boundary/value overfit; buffer | Rule+adaptive verification fixes all known historical proxies (C/D/E/F s1000 19–21); absent/late on some fresh due budget/trigger | Historical fixed; fresh still partial |
| Certificates stale/mutation | tested flag gate mutation/tamper | Rule IDs not content-bound; mutable status | E/F content hash `CertifiedGate` rejects; B/C/D emit mutated | Fixed for E/F; 100% tested mutation cases |
| Invalid constraints/rare exceptions | fresh `f_rare_*`; D/E lose rare hidden success vs B; F invariant checks0 | Invariant layer inferred bounds only, no independent domain invariants; reserve/rollback | Invariant layer no detections; verification rollback can hurt rare mechanisms | No benefit; can regress |
| Ambiguous stochastic | original 3, sealed 2, fresh 2 | No stochastic/probabilistic representation; per-action gating insufficient | E/F uncertainty flags but safe actions still emit wrong accepted; zero-false-SAFE ambiguous 0/3,0/2,0/2 | Not fixed; target fails |
| Timeouts | historical C/D/E/F few; sealed/fresh 1–4 per config; A/B more | Candidate synthesis/refit slow; per-run3s cap; B original fit slow | Bug fix+fast fit reduces CPU; no timeout-layer in Phase22; B timeout at fresh 3–4 | Persist; bounded and recorded |
| KeyError crashes | A only (12/27/14); B–F zero | Stale deferred latent node maps (Phase21 bug) | B-F `_fit_pool_batch` recomputes latents; diagnostic proof of zero | **Fixed for B–F** |
| Negative-control over-abstention | fresh E/F control success0/2 vs B1/2; sealed E/F ctrl_ho_b unc `verification_unresolved` | Uncertainty/verification treats observable boundary mismatch as unresolved/global | E/F certificate uncertainty abstains; not needed | Regression in safety tradeoff |

## Earliest incorrect assumption / causal chains

1. **Monotonic counter trigger:** assumption that same observed state/action repetition is necessary to invoke latent search → no hypothesis generated. State verification probe schedule too late/limited → need at405. Even after need recognized, fast observed-effect synthesis/validator fails threshold effect → no genuine model. E/F marks uncertain but leaves wrong non-uncertain actions.
2. **Wrong proxy acceptance:** short validation sequences ≤4 in Phase21; Phase22 rule/adaptive fixes historical because 6–15 action structured/BFS sequences reach boundaries; on fresh, reserve reduces construction and new mechanisms beyond templates make B best.
3. **Ambiguity:** deterministic template assumptions + per-action uncertainty insufficient; base model assigns SURVIVED to other actions that are also wrong; no probabilistic/global UNKNOWN policy; zero false-safe handling remains0%.
4. **Reserve budget:** fixed20% reserve costs fresh construction/hidden discovery; verification gains are mechanism-specific; F invariant/relationship adds overhead and no measurable benefit; E/F over-abstain controls.
5. **Implementation fixes:** KeyError eliminated for B-F; timeouts remain; original fit slowness for B due no fast fit; engineering optimization scaled verification cost.

## Failure counts / trace evidence

- KeyErrors: A 12/27/14 historical/sealed/fresh; B–F 0. Timeouts: historical A4/B2/C1/D1/E0/F0; sealed A3/B3/C2/D2/E1/F3; fresh A3/B3/C3/D2/E2/F4 at budget500 (all-budget totals differ; raw summaries).
- Raw selected records/learned mechanisms/traces in `raw/*_results.json`, `traces/selected_traces.json`; certificate/mutation in `raw/verification_effectiveness.json`; reproduction in `evidence/REPRODUCTION_COMMANDS.md`.
