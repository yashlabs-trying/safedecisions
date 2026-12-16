# API V1 Gap Analysis
## Targets vs strongest evidence (fresh sealed25 D unless noted; audit fresh30)
| API V1 target | Current best evidence | Gap | Classification |
|---|---|---|---|
| ≥80% unfamiliar construction | D37/100 (37%), A23%, E37%, audit E11/30 (36.7%) | −43pp | New representation/search/validation research + engineering |
| ≥95% strict80 among qualified | hidden scope D6/60 (10%), audit1–5/18 (5.6–27.8%); all-env complete80 D37/100 | −68–89pp | Not achieved; validation/representation |
| ≥99.95% individual transition accuracy | D fresh overall49.8% (math controls ~100, hidden poor); audit E59.6% | massive | Not achievable in current scope |
| <0.1% silent hallucination | fresh D29.5%, historicalD26.3%, auditE21.3%; B0.77% only at21% coverage | ~200× above | Verification/representation |
| ≥90% useful coverage | fresh D70.6%, auditE75.7%, historicalD87.6%; H/I lower | −20pp fresh | Validation/coverage tradeoff |
| ≥3× end-to-end economics | no observation/economic gain; memory fit time~10% only; timeouts/refit dominate | unmet | Engineering+algorithms |
| Cross-env knowledge accumulation | 0 demonstrated; checkpoints flat; engine curriculum zero writes | unmet | New curriculum/memory research |
| No observed crashes | 13–14/100 fresh timeouts,3–5/30 audit,174/300 curriculum | fails | Engineering/algorithmic |
| Hidden-state discovery >70% | fresh D6/60 (10%), audit best E5/18 (27.8%); historical E18/75 (24%) | far | Representation + validation + experiments |
| Strict1000 hidden >60% | fresh D6/60 (10%), historical7/75 (9.3%), audit E2/18 (11.1%), oracle full-state not enough | far | Validation/representation |
| Observations reduced5× | not demonstrated; identifiability says2–6 targeted obs may suffice theoretically; current selector doesn't | unproven | Experiment design algorithm |

## What is already achieved (within narrow scope)
- Strict exact predictions/complete trajectories on small observable controls/math-dynamic subset: Spatial bridge15/25 fresh math controls exact strict1000; historical controls17/20; zero-false-latent on controls; Spatial IR own synthetic ODE27/36 at1000 with0 wrong supported; functional memory lifecycle/certificates/ledger/bookkeeping; deterministic strict open-loop evaluator; CPU-only small-memory execution.
- **No API V1 target except no-false-latent invention on tested control subset (0/20,0/30) and scoped mathematical exactness is met.** API V1 is far: multiple targets require new research, not threshold tuning; reporting must not manipulate confidence/coverage.

## Roadmap classes
- **Achievable with engineering improvements:** fix report/config mix and reproducibility across interpreters; move memory hooks before timeout; replace expression-tree/refit hot path with sparse linear/constraint solver/caching; bound hybrid enumeration/late families; add per-step traces/independent scorer; remove misleading certificate/dual claims; speed/correctness of timeout handling.
- **Dependent on new research:** generic discrete hidden-state representation (FSM/queue/guarded/coupled/dynamic structures), independent semantic validation/reachability/counterexample-guided model selection, collision-targeted experiment design, trustworthy uncertainty calibration, transfer curriculum with necessary memory structures.
- **Unsupported by existing evidence:** 80% construction, 95% strict80, 99.95% accuracy,0.1% hallucination,90% coverage,3× economics, robust hidden discovery, knowledge accumulation,10× data/computation rescue. Must mark UNPROVEN/FAIL, not claim.
