# 11 — Two-Memory Architecture and Knowledge Understanding Audit

## Production status

- **Persistent current world state:** exists per trajectory in Rust state/session and model state tuple; no durable cross-session current-state service.
- **Permanent mechanism memory:** absent in production; `transfer.py:RuleLibrary/Mechanism/validate_transfer` standalone only; no retrieval in `discover_environment`.
- **Adaptive mechanism memory:** absent in production; each discovery creates a fresh `EvidenceStore` and returns; no disk persistence/safe executable serializer.
- **Promotion/invalidation:** `DriftMonitor` and `EvidenceStore.invalidate_rule` standalone; no automatic promotion to permanent memory, no cross-process invalidation or version store.
- Phase18 Stitch worker prototype exists only on `research/phase18-stitch`; production unchanged; pickle persistence in experiment is unsafe for deployment and `LearnedWorldModel.to_rule_json()` has no deserializer.

## Audit of Phase18 memory improvement

Source: `reports/phase18/raw/stitch/inprocess_summary.json`, `persistent_result.json`; `research/stitch/experiments/two_memory.py`.

- 60-env curriculum: 6 mechanism families ×8 variants (same templates/labels/obs schemas; varying initial/caps) +6 misleading similar +6 changed-after-deployment.
- Results: cold54/60 complete, wall4.86s, mean discovery actions89.5; exact cache56/60,2.83s,18 reuse; parameterized schema cache56/60,0.82s,41 reuse; persistent new process56/60,0.095s,52 reuse,9.9 discovery actions; validation probes mean~29.2; 74 negative-transfer candidate rejections. Stitch CLI compressed 23-rule corpus1.647× (5 inventions,7ms) but produced no observation reduction beyond schema/parameterized caching.
- Similarity: most curriculum variants (48/60 repeated family) share exact mechanism template/labels/observation shape; 6 misleading share interface only; only 6 changed require genuinely different behavior—all/almost all changed still fail. Exact cache helps duplicates; parameterized cache helps known schemas; memory does **not** solve truly unfamiliar mechanisms or stale/changed mechanisms.
- Applicability validation used standalone `audit_adapter` probes; rejection worked for tested counterexamples, but changed/unprobed behavior escapes. Memory makes repeated/similar discovery cheaper (roughly9× actions/51× wall in curriculum), not more capable at unseen mechanism discovery.
- Knowledge to retain: normalized interface/observation schema, validated executable rules with parameter bindings, applicability conditions and counterexample/validation scope, version/dependencies, latent-state abstractions/update rules; NOT full raw histories, unvalidated syntactic Stitch abstractions, or self-attested certificates. Must be content-addressed, safely serialized, adversarially validated on transfer, invalidated on drift.

## Conclusion

Missing memory is **not** the cause of 0/20 hidden or open-loop rule errors; it causes repeated discovery cost and prevents accumulation. Production two-memory is absent. Stitch-style abstraction adds syntactic library compression, not automatic mechanism knowledge; caching explains measured gains.
