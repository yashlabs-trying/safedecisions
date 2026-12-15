# 10 — False SAFE and Verification Audit

## What "SAFE" actually means in Phase21

There is **no independent `SAFE` verdict** in Phase21 discovery:
- `GatedModel` (`phase20.mechanisms`, imported by `phase21.engine`) emits a prediction if `action_status[label]=="SURVIVED"` and model is a `LearnedWorldModel`; `SURVIVED` is assigned when the fitted rule matches **all observed evidence** for that action and synthesis is not unresolved.
- The evaluator defines "false-SAFE prediction" as an emitted prediction with `accepted=True` that differs from the real observed outcome (state/acceptance/reward/terminated/invariants). Thus 3,158 false-SAFE is a *prediction-level* accepted-wrong count, not a `QualifiedSimulator` verdict count.
- `validated_latent_discovery` is a mutable boolean set by `_adopt_candidate` when fresh validation passes; it is returned in `metrics` and report JSON, not part of a content-addressed model certificate.
- Final model status `SUPPORTED_WITHIN_SCOPE`/`validated` metadata from Phase17/20 are self-attested by constructor; no independent verifier or content hash is checked at prediction time.

## Explicit denominators (E, original 36 envs)

| Budget | Rows | Emitted | Coverage | Wrong emitted | Hallucination | Accepted emitted | Accepted wrong (false-SAFE) | False-SAFE % of accepted | Accepted acc | Validated-latent false-SAFE |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 36,000 | 23,109 | 64.19% | 16,895 | 73.11% | 19,184 | 14,361 | 74.86% | 25.14% | 0 |
| 10 | 36,000 | 30,961 | 86.00% | 17,156 | 55.41% | 26,820 | 14,349 | 53.50% | 46.50% | 1,157 |
| 20 | 36,000 | 32,867 | 91.30% | 12,984 | 39.51% | 27,118 | 10,152 | 37.44% | 62.56% | 2,567 |
| 50 | 36,000 | 30,648 | 85.13% | 5,352 | 17.46% | 25,601 | 4,907 | 19.17% | 80.83% | 461 |
| 100 | 36,000 | 33,140 | 92.06% | 4,150 | 12.52% | 26,446 | 3,396 | 12.84% | 87.16% | 357 |
| 250 | 36,000 | 33,312 | 92.53% | 4,661 | 13.99% | 25,797 | 3,469 | 13.45% | 86.55% | 171 |
| 500 | 36,000 | 33,614 | 93.37% | 4,328 | 12.88% | 26,091 | 3,158 | 12.10% | 87.90% | **111** |

(At budget500 exactly 111 false-SAFE predictions occur in models with validated-latent flag; `raw/error_and_monitor_audit.json` has exact breakdown. Values at earlier budgets in this table come from raw; validated-latent overlap only computed at 500 in audit.)

## Certificate/verification audit findings

1. **Not based on independent evidence at prediction time:** validation evidence is real but finite and self-generated during the same discovery process; no held-out-independent verifier gates predictions. A rule that fits observed+short validation is treated as trustworthy.
2. **Not content-bound:** diagnostic `raw/certificate_mutation.json`: on an E budget500 `flag_dev_gate` model, mutating an action effect to constant 999 and calling `compile_python()` leaves `rule.id` unchanged (`id_unchanged=True`), `validation_scope` unchanged, gate status `SURVIVED`, `validated_latent_discovery=true`, and `gate.predict` still emits accepted. No content hash/validation scope/version check occurs in `GatedModel.available`.
3. **Changed mechanisms do not invalidate previous certificates:** adoption/rollback updates internal statuses; there is no versioned certificate store, dependency invalidation, or certificate check at simulation time.
4. **Validation scope not checked:** validation scope only stores evidence counts/accepted counts; no coverage of state conditions, action boundaries, latent initial values, or trajectory horizons; gate does not inspect scope.
5. **Candidate can self-certify:** `_adopt_candidate` checks its own chosen fresh sequences with its own frozen model, accepts if predictions match, then refits on same evidence; there is no competing hypothesis/uniqueness requirement or independent observer.
6. **No uncertainty propagation:** action rules have binary statuses; dependent derived/effects and latent state predictions have no propagated confidence; if an action is SURVIVED, downstream predictions are emitted as accepted. Missing latent states/gating emit visible rules with confidence.
7. **Unsupported latent predictions remain marked SAFE/emitted:** wrong proxies (`mode_ho_accum`, `mode_ho_four`, `mod_ho_accum5`, etc.) were validated and emitted accepted predictions (111 false-SAFE in validated models; more wrong-emitted nonaccepted outcomes).

## Smallest defect responsible

**Self-attested, non-content-bound validation and prediction gating:** `GatedModel` trusts a mutable `SURVIVED` map and `_adopt_candidate` trusts matching its own short validation sequences, without a content-addressed certificate, uniqueness/equivalence check, long-horizon/boundary coverage, or independent verifier. This is an engineering defect (certificate/verifier design) combined with an algorithmic short-horizon validation limitation. Phase19 already identified certificate-free verification; Phase21's 111 validated-latent false-SAFE and mutation test confirm it persists.

## Diagnostic monitoring impact

If predictions on hidden/ambiguous envs with `validated_latent_discovery=false` are abstained (diagnostic monitor; controls retained), E budget500: emitted 27,000/36,000 (coverage 75.0%), matched 26,875 (accuracy 74.65% of all steps), hallucination 125/27,000=0.46%, false-SAFE 115 (0.56% accepted), precision among emitted 99.54%. This removes ~96% of false-SAFE at cost of coverage 93.4→75.0% and blocks blanket-refusal criticism only partially (still high coverage but abstains whole hidden environments). Calibrated scope/uncertainty enforcement is worth pursuing, but not as a substitute for improving actual construction.
