# 12 — Fundamental Verification Problem

## Diagnostic (`raw/diag_verification.json`, `traces/verification_false_safe_trace.json`)

Validated resource_gate model (`v2-fami-002`), action `enable` at state `[0,1,0,0]` where reality rejects `enable`:

- Before mutation: verdict `UNSAFE` (precondition false).
- After mutating only precondition AST to `true` (content hash `ab240cc155a1...` -> `14de425568ff...`, changed=True) while leaving rule.id, evidence_ids, status, version, validation_scope and `metadata["validated"]` unchanged (`rule_id_unchanged=True`, `evidence_ids_unchanged=True`, `metadata_validated_unchanged=True`):
  - verdict after mutation = **`SAFE`** (`model_safe=True`, `reality_safe=False`) while actual action is rejected.
- Without independent verifier: `admit_simulated` accepted full-sim wrong model class2 (`True`); `admit_observed` accepted wrong reward 9999 (`True`); `admit_candidate_prediction(scope_trusted=True)` accepted wrong reward/terminal (`True`).
- Unvalidated models: 0/3000 false SAFE via blanket UNKNOWN, accepted coverage0% (Phase17-Q), not proof of fidelity.

## Smallest defect and code

- `ActionRule.id` (`phase17/model.py:__post_init__`) hashes label/pre/effects only at creation; mutating fields (e.g. `adapters.corrupt_model`) never recomputes id; `LearnedWorldModel.metadata["validated"]` is a mutable boolean from `discovery.py`; `validation_scope` records counts not state-condition coverage; evidence_ids are references not verified against current AST.
- `QualifiedSimulator._rule_bad_reason/predict/verify_plan_safe` (`phase17/uncertainty.py`) trusts id/status/evidence presence/metadata validated and returns `model_safe=True, reality_safe=False` for model-consistent SAFE plans; callers can conflate model_safe with reality_safe. No content hash, no independent observation, no coverage check per state condition.
- `rl.py:admit_simulated/admit_observed/admit_candidate_prediction` checks types/scope flag and calls optional caller verifier; verifier contract checks state/reward/terminal but not action acceptance when state unchanged; without verifier accepts wrong experiences.

## Immediate engineering corrections vs fundamental limits

Engineering: content-addressed canonical model/rule certificates over AST+types+initial+evidence+scope+verifier version recomputed on any mutation; evidence-support/condition-coverage validation; mandatory independent verifier for SAFE/RL including acceptance and all outcomes; remove self-asserted `scope_trusted`; version/rollback on drift; safe serialization; never treat model consistency as fidelity. Fundamental: unobservable hidden mechanisms or stochastic outcomes cannot be certified by consistency alone—must return UNKNOWN/uncertain and require interventional identification; deciding identifiability is research (latent state/behavioral equivalence).
