# Independent Certification

## Implementation (Layer 7)

- `_model_canonical_payload(model)`: canonical JSON of model name/env, var_names/types, initial state, all action rules (precondition render, effects render, status, version, alternatives), derived rules/order, reward/termination/invariants, model status/unresolved.
- `model_content_hash`: SHA-256 of canonical model payload. **Live content hash**, independent of rule IDs (which remain stale after mutation).
- `Certificate`: `model_hash`, `scope` (evidence records, actions, validated latent, hypothesis, latent vars, rule status, verification actions, adaptive depth, unresolved assumptions, uncertain actions, verifier version), `content_hash` over model_hash+scope+verifier, `uncertain_actions`, uncertainty.
- `CertifiedGate`: wraps base `GatedModel`; on every `available`/`predict`: if uncertainty global -> abstain; if label uncertain -> abstain; if `cert.verify(model)` false -> `stale_certificate` abstain; else base predict. Checks content hash against live model content, so any rule/latent/initial/scope change stales cert.
- E/F issue certificates at finalization; all models get a certificate object (valid or global uncertainty). `metrics` record certificate_hash/model_hash/certificate_valid/stale/uncertainty/scope rejections. Candidate models do not self-certify; certificate built by verification layer after construction with scope records; however certificate is generated in same process from evidence—it binds content and scope but cannot independently prove fidelity without external observations.

## Tested properties (`raw/verification_effectiveness.json`)

1. **Rule effect mutation after certification** on `p21_flag_dev_gate` budget500:
   - B/C/D: no certificate; mutate effect, recompile, gate still emits accepted (`SURVIVED`); rule ID unchanged.
   - E/F: `cert.verify(model)=False`, gate emits False reason `stale_certificate`, stale_rejections1. **100% detected**.
2. **Invalid certificate contents:** tamper `cert.content_hash` to zeros; gate rejects `stale_certificate`, `cert.verify=False`; **100% detected** in tested case.
3. **Rule ID binding:** rule IDs remain unchanged after mutation in all configs (same Phase19 defect); E/F certificate catches via content hash, B/C/D do not.
4. **Latent update/parameter corruption after certification:** covered by same model hash (part of action effects/initial/params); E/F stale detection applies; values not directly serialized except rendered effects/initial included.
5. **Scope changes/evidence/dependency:** certificate scope is fixed; any model AST/rules/initial change changes hash. Scope itself is stored in Certificate object (copy); external modification to `cert.scope` would not change cert.content_hash? `verify` recomputes hash using `self.scope`, so scope tamper makes content_hash mismatch unless attacker also changes hash; invalid content detection catches.
6. **Stale after dependency mechanism change:** model hash includes all actions/reward/termination/invariants; changing any rule/derived/latent effect/initial invalidates. It does not track environment version changes (world drift) because no environment-version binding; certificate scope is model/evidence-local.
7. **Behavioral equivalence/multiple models:** certificate binds one selected model, doesn't record unresolved equivalent alternatives except uncertainty reason/competing check; should include equivalence class future.
8. **Three guarantees kept distinct:** content hash/internal consistency does not claim fidelity; `validated_latent_discovery` is evidence/validation scope flag, not derivable from hash; raw evaluation independent of certificate.

## Results

- E/F certificate_valid: historical 36/36 models at budget500, sealed32/32, fresh30/30 (even failed/uncertain models get a record with uncertainty reason; some global uncertainty certificate has content hash but gate abstains). Stale detection tested 100% (E/F), B/C/D 0% (no certificate).
- Certificates do not improve construction/hidden-discovery metrics directly: E/F vs D differences mostly uncertainty abstention; fresh coverage/accuracy lower due abstention. Certification solved stale/mutation trust defect but not correctness/ambiguity/API V1.
- Remaining gaps: no external independent verifier/trusted reference evidence signature; certificate built by same process from self-generated evidence; no environment-version/dependency bindings to external registry; no quantitative uncertainty/probability; scope lacks explicit boundary coverage/conditions; competing equivalent models not represented as equivalence class.
- **Assessment:** Layer7 is necessary and works for its tested content-binding/stale-detection role (100% tested cases, unlike B/C/D), but must be complemented by independent verifier evidence and scope enforcement to prevent unsupported knowledge; it is an engineering/safety layer, not a discovery algorithm.
