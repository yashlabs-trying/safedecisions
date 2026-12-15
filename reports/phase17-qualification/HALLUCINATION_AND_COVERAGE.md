# Hallucination, False SAFE and Coverage Qualification

## Independent V2 metrics (held-out trajectories)

- Resynchronized full run (two 80-step trajectories per env, 18,720 requested transitions):
  - Raw: emitted 16320/18720, matched 15574/16320 (95.4%), raw hallucination 4.6%.
  - Qualified acceptance (first trajectory): accepted 7622/9360 (81.4% coverage), accepted correct 7320, accepted accuracy 96.0%, silent hallucination 4.0%.
- Strict open-loop all 120 (80-step): complete 57/120 (47.5%); qualified accepted 7769/9600 (80.9% coverage), accepted accuracy 88.6%, silent 11.4%, abstention 19.1%.
- False UNKNOWN: at least 347/8203 correct raw predictions refused in resynced full run (≥4.2%), plus missing/UNKNOWN models; hidden-latent qualified accepted coverage 100% despite only 83.2% accuracy (overconfident).
- Environment-level clustering: categories/instances are correlated (same world dynamics across trajectories); transition-level counts overstate independent evidence. Construction success CI is reported per environment (56/120, 95% Wilson 38.0–55.6%); rare exit targets are not substantiated.

## Why did 0/3,000 false SAFE appear in Phase 17 report?

Independent inspection and tests:
1. Original test copies a learned model, sets `metadata["manual_unvalidated"]=True` and `validated=False`, then calls `verify_plan_safe` on 3000 random 3-step plans. QualifiedSimulator returns **UNKNOWN** for every action because unvalidated metadata fails `_rule_bad_reason`; accepted prediction coverage is **0%**. This is blanket rejection, not improved model discovery/uncertainty; reproduced `unvalidated_false_safe=0` but `unvalidated_acceptance_coverage_pct=0.0`.
2. Independent test with a **validated corrupted** model (one precondition removed, alternatives cleared, metadata validated=True) produced verdict **SAFE** while reality rejected the action: validation false SAFE true; on reachable rejected states, **715/715 (100%)** corrupted wrong-accept queries were accepted; single-plan verdict SAFE (`false_safe_and_rl.json`). Thus the 0/3000 guarantee depends solely on a validation flag and competing-alternatives retention, not on independent reality verification. (With retained alternatives, the same corruption returned UNKNOWN due competing-hypothesis disagreement.)
3. Full V2 hidden-latent models are status SUPPORTED and qualified acceptance coverage 100% with 16.8% silent error; validation cannot detect unmodeled hidden state.

## Conclusion

The improvement on the original 0/3000 test is **not** evidence that false SAFE is solved: it is conservative blanket refusal of explicitly unvalidated partial models. At meaningful coverage on genuinely unseen V2 environments, silent hallucination is **4.0–11.4%**, far above the <0.1% API target; accepted coverage ~81% is also below 90%. Accuracy-versus-coverage at data budgets is in DATA_EFFICIENCY; low budget 5–50 has 27–62% silent error.
