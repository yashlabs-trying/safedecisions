# API V1 Readiness
## API V1 requirements vs best Phase25 combined (config D, fresh sealed25 unless noted)
| Requirement | Best evidence | Status |
|---|---|---|
| ≥80% unfamiliar construction in declared scope | D 37/100 fresh (math-dynamic15/25; hidden poor); E 44/100 historical (includes hybrid 80-step only); target fail | FAIL |
| ≥95% strict80 on qualified | Fresh hidden best D6/60 (10%) / E6/60; historical A/D12/75 (16%), E18/75 (24%); overall D fresh complete80 includes controls 37/100 | FAIL |
| ≥99.95% transition accuracy | D fresh overall49.8%; math-affine solved exact but hidden ~1–50%; no qualified scope near target | FAIL |
| <0.1% silent hallucination | Best fresh B0.77% at21% coverage only; D29.5%, A39.5%; historical A/B26–28% | FAIL |
| ≥90% useful coverage | Fresh D70.6%; historical D87.6% / A88.7%; B21% fresh | FAIL |
| 3×/5× economic savings | No 2×/5× observation reduction; math support reuse ~10% fit time; integration wall not better; timeout cost high | UNPROVEN/FAIL |
| No crashes/timeouts | 13–14 timeouts/100 fresh (math_affine2 10, irregular3–4); 1 historical E+ timeout; timeout target0 unmet | FAIL |
| Demonstrated knowledge accumulation | Phase24 curriculum null; Phase25 engine math curriculum timed out/no writes; direct math adapter flat success at checkpoints0–100 | UNPROVEN |
| Negative transfer detection ≥90% | Direct math memory rejects/revokes 5/5 misleading changed-semantics priors; n=5 controlled, not a calibrated rate | UNPROVEN |
| False SAFE on tested safety cases=0 | Fresh ambiguous zero-FS10/10, whole refusal5/10; hidden false-SAFE D16,156 historical19,005; large accepted errors | FAIL overall |

## Phase25 research targets
Representation coverage historical65/75=86.7% (target80% min MET; fresh structural ~55%); hidden-state discovery best fresh6/60=10% (target40%, fail) / historical E18/75=24% (fail); unfamiliar construction fresh D37/100=37% (target60% fail) / historical E44/100=44% fail; strict hidden1000 freshD6/60=10% / historicalD7/75=9.3% (target30% fail); silent hallucination best targeted<10% failed (D29.5% fresh, but B0.77% at21% coverage is not useful coverage; historical best26.3%); useful coverage≥85% not met on fresh (70.6%); validated-model precision80% not met (E structural ~19% historical /8% fresh; behavioral genuine/validated ~22–43%); observation reduction2× unproven; negative-transfer detection90% unproven; crashes0 unmet. Uncertainty intervals: n=100 fresh/60 hidden, n=75 historical hidden, staged n=10, math adapter n=20; small n makes brief gains fragile (transient); observed failures are decisive. Do not claim API readiness.

## Decision
**NO GO for production/API V1** for the unified engine; **CONDITIONAL GO for research** on the minimal Spatial IR difference-discovery bridge and selected hybrid guarded/coupled counter schemas behind stricter validation. API V1 requires solving discrete hidden representation+validation, timeouts, calibration and knowledge transfer first. Detailed final verdict/answers in `22_FINAL_INTEGRATION_VERDICT.md`.
