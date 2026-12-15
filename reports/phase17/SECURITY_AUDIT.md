# Security and Architecture Audit

## Audited properties and findings

| Property | Status | Evidence / note |
|---|---|---|
| Arbitrary generated-code execution | **PASS / avoided** | Rules are restricted AST tuples; no `eval`/`exec` of generated strings or Python. `compile_py` builds closures from typed AST. Only existing Rust `Program::compile` executes Graph IR.
| Credential exposure | **PASS** | No credentials read/logged/committed; no paid API/LLM provider invoked.
| Hidden evaluator access / ground-truth leakage | **PASS in constructor path** | Automatic constructor receives only `GenericEnvironment` observations/actions/rewards/terminations/invariants; evaluation grading/replay is separate and not passed to synthesis. Tests use disposable fixtures; frozen world truth is not visible to adapter/learner. (Qualification harness of course reads truth for scoring, separated by role.)
| Circular verification | **Mitigated** | Rust Graph IR compiled and run independently; RL experiences additionally checked by caller-supplied independent verifier; model-SAFE separated from reality-SAFE. Residual: RL verifier must be genuinely independent; if caller passes the same model, verification is circular (documented requirement).
| Benchmark-specific logic | **Absent from production modules** | Frozen families are imported only in evaluation/fixture module; learner uses generic expression synthesis and action labels. Activation fixture reference predictors live in evaluation harness only.
| Incorrect confidence claims | **Mitigated** | No universal equivalence claim; validation scope recorded; UNKNOWN for unvalidated/unsupported/contradicted/stale. Residual: low-budget validated models can still be wrong (2 frozen cases); probes are scoped, not proofs.
| Unbounded hypothesis growth | **PASS** | HypothesisManager max 12/target, 96 total; alternative expressions complexity-filtered; contradiction pruning.
| Unbounded state enumeration | **PASS for compact learner; explicit learner bounded in tests** | Compact synthesis uses bounded examples/subsets/depth; no global state enumeration in production path. Evaluation explicit baseline capped.
| Unsafe environment probes | **PASS** | All probes against authorized disposable in-memory/temporary fixtures; no arbitrary filesystem/network commands; fixtures are pure Python/in-memory or temp-directory fixtures in baseline. Constructor does not probe arbitrary processes.
| Incorrect dependency invalidation | **PASS in tested cases** | Drift invalidates affected action rules and dependent derived logic; repair preserves unaffected ids 6/6; RL invalidation propagates to dependency-tagged experiences. Residual: derived dependency propagation heuristic is coarse.
| Race conditions | **N/A / low risk** | Single-process synchronous Python; no threads; subprocess driver is single request/response. Parallelism not used.
| Stale evidence reuse | **PASS** | Evidence immutable with ids/sequences; post-drift repair excludes old-version evidence for changed rules; stale rules refused by QualifiedSimulator.
| Incorrect reward admission | **PASS in tests** | Class 3 quarantine; independent verifier rejects mismatches; 3/3 original + 3/3 novel exploits rejected; 78/78 contamination rejected.
| Excessive memory consumption | **Low risk in tested scope** | Evidence logs grow with interactions (median ~900/world; full A suite ~108k records across 120 runs), bounded fixture state; no persistent DB/cap enforced by default (engineering follow-up).
| Unnecessary dependencies | **PASS** | Production Rust dependencies unchanged (`serde`, `serde_json`); Phase 17 uses Python standard library only.
| Duplicate logic | **Mitigated** | No second simulator; Python model mirror is the learned executable representation; Rust Graph IR is the native executor and is cross-checked. Evaluation harness has independent predictor references only for fixtures.
| Unnecessary LLM calls | **PASS** | Zero LLM calls; optional hook disabled; no token/cost.

## Residual security/safety risks

1. `phase17_driver` path can be overridden by environment variable; in production pin/verify binary path and signature.
2. Python synthesis has no hard wall-clock limit in production discovery (evaluation applies signal timeout). Add a resource policy before exposing to untrusted large environments.
3. Evidence store is in-memory JSON; add bounded retention/lineage persistence for long-lived deployments.
4. RL experience verification must come from a genuinely independent source; document as a hard caller contract.
5. Model-generated Graph IR preconditions/effects run in the validated Rust parser but can still encode semantically wrong rules; validation scope must remain explicit.
