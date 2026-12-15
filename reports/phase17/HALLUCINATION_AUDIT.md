# Test F — Hallucination Qualification

Definitions preserved:
- Raw hallucination = incorrect emitted predictions / emitted predictions.
- Silent hallucination = incorrect accepted predictions / accepted predictions.
- Acceptance coverage = accepted predictions / requested predictions.
- Detection recall = detected incorrect predictions / all incorrect predictions.

## Exact validated learned models (held-out random trajectories, 1,000/family)

| Family | Raw hallucination | Silent hallucination | Acceptance coverage |
|---|---:|---:|---:|
| distributed_workflow | 0.0% (0/1000) | 0.0% (0/1000) | 100.0% (1000/1000) |
| filesystem | 0.0% (0/1000) | 0.0% (0/1000) | 100.0% (1000/1000) |
| git_repository | 0.0% (0/1000) | 0.0% (0/1000) | 100.0% (1000/1000) |
| infrastructure | 0.0% (0/1000) | 0.0% (0/1000) | 100.0% (1000/1000) |
| software_python | 0.0% (0/1000) | 0.0% (0/1000) | 100.0% (1000/1000) |
| sqlite_database | 0.0% (0/986) | 0.0% (0/986) | 98.6% (986/1000) |

## Hidden-mechanism variations not used during development

- Injected hidden perturbations (constant offset, conditional effect, threshold block, dropped action): **20/20 detected (100.0%)**; median detection step 3.5; undetected: [].
- After detection, stale rule acceptances: **0**.
- False alarms on unperturbed controls: **0/6**.
- Partial-model false SAFE stress: previous 3,000/3,000 → Phase 17 **0/3,000** via UNKNOWN boundary (Test E).

## Uncertainty calibration & tradeoff

- Validated exact models: 100% accepted accuracy at 98.6–100% coverage; 0 silent hallucination.
- At 100-action budget (Test C): active qualified accepted accuracy 98.4% at 85.3% coverage, silent hallucination 1.6%; raw unvalidated hallucination 8.4%.
- At lower budgets, Phase 17's boundary correctly refuses unvalidated models (0 acceptance coverage) rather than emitting accepted hallucinations; this is honest abstention but hurts coverage.
- Competing hypotheses cover residual ambiguity: 80.8% counterfactual coverage, 100% emitted accuracy; outside-grammar 4/4 eventually UNKNOWN, with 4 brief wrong agreements before elimination (reported weakness).

## Conclusion

Low silent hallucination is not obtained by rejecting almost all useful predictions on
validated models (98.6–100% coverage retained). It is, however, dependent on validation
budget and independent evidence; raw low-budget models must not be trusted as SAFE.
