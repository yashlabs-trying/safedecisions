# 01 — Current System Architecture (Implementation-Level)

## Scope of what actually runs in Phase17 production

`discover_environment` (`phase17/discovery.py`) is the only production constructor path. It:
1. wraps an environment in `InteractionAdapter` (`interaction.py`: `GenericEnvironment`, `InteractionAdapter.reset/observe/available_actions/execute/snapshot/restore`, `Counters`).
2. creates local `Explorer` + `EvidenceStore`.
3. explores (`Explorer.explore`, `exploration.py`) with strategy `hybrid`/`sequential`/`random`, storing `EvidenceRecord`s.
4. calls `synthesize_world_model` (`model.py`) which calls `ExpressionSynthesizer` (`learner.py`).
5. runs CEGIS-style loop: probe retained alternatives (`_probe_alternatives`), random trajectory refinement (`Explorer.random_trajectory_refinement`), re-synthesize.
6. marks `model.metadata["validated"]` true if one validation round had `used>0` and zero mismatches; stores `DiscoveryResult`.
7. optional `LearnedWorldModel.compile_graph_ir()` consumed by unchanged Rust `Program::compile` via `engine.py`/`examples/phase17_driver.rs`.

The following modules exist but are **not invoked by `discover_environment`**:
- `adapters.py` (`AdapterHypothesis`, `audit_adapter`): standalone adversarial audit; not an automatic adapter-retrieval/validation phase.
- `hypotheses.py` (`HypothesisManager`): used by synthetic Test D harness; discovery instead stores small `ActionRule.alternatives` expression lists.
- `drift.py` (`DriftMonitor`, `classify_drift`, `repair_actions`): standalone correction loop; not called by discovery.
- `transfer.py` (`RuleLibrary`, `Mechanism`, `validate_transfer`): standalone; no persistent memory retrieval in discovery.
- `uncertainty.py` (`QualifiedSimulator`): external qualification wrapper; not used inside `discover_environment` (models are emitted with metadata validated flag and alternatives).
- `rl.py` (`ExperienceAdmissionEngine`): external experience gate; not integrated with constructor.
- `evidence.py`: used for per-run immutable records; no persistence to disk across processes.

Phase 18 RALib/cvc5/Stitch/combined code is on separate experimental branches/worktrees and not in production.

## Component obligations

| Component | Inputs | Outputs | Algorithm | Assumptions | Manually encoded knowledge | Learned knowledge | Discarded information | Incorrect-assumption behavior | Limits / files |
|---|---|---|---|---|---|---|---|---|---|
| Interaction | env object/state | observations/action set/outcomes/counters | direct calls; deep-copy snapshot; counters | capabilities snapshot/restore true for Explorer.initialize; deterministic state | environment protocol and return semantics | none | full hidden state if env.observe hides it; history unless adapter supplies | if hidden not observable, later learner sees non-Markov data; if snapshot unsupported initialization raises | `interaction.py:InteractionAdapter`, `Counters` |
| Observation/state abstraction | observed tuple | coordinate slots `v0..vN`, inferred bool/int/real types | infer_types over all records; no entity/latent discovery | flat fixed-length scalar tuple is complete Markov state | tuple slot assumption, simple type inference | types from observations | variable names/semantics/entities/history/hidden variables | hidden state omitted; same visible tuple conflates different futures | `model.py:synthesize_world_model` var_names; `learner.py:infer_types` |
| Exploration | adapter labels/state snapshots | transitions in EvidenceStore | alphabet sweep + action/context-pair novelty (`info_gain`), random, sequential; BFS/priority states; max_states 160, 50% budget | finite action list; snapshots valid; value rarity proxy for informativeness | budget/fraction/context score weights | explored state/action subset | unvisited states/actions; trajectory history; hidden state | first divergence states may never be observed | `exploration.py:Explorer.explore`, `_ctx_tables`, `step_from` |
| Active hypothesis probing | synthesized rule alternatives | new evidence | `_probe_alternatives` picks states where candidate precondition/effect alternatives disagree (up to 4/3 per action, 140/round) | alternatives include true candidate; state snapshots exist | candidate priority/caps | eliminates alternatives inconsistent with probes | alternatives not generated are never probed | spurious model accepted if correct expression absent | `discovery.py:_probe_alternatives` |
| Rule discovery/synthesis | transitions | `ActionRule` pre/effects, derived rules, reward/termination/invariants | bounded expression enumeration/dedup+complexity; DNF for bool; depth≤4 decision-tree fallback; derived detection max_depth1, no nested if, size≤50 | correct mechanism belongs to bounded ast families | expression operator set, constants {0..5,-1}, max depth/candidates, complexity bias, derived heuristic | concrete rule ASTs/alternatives | unseen grammar primitives (mod generation, self-nonlinearities, entity axes, relations), deep interactions | returns UNKNOWN for inconsistent features/fit failure; otherwise overfits sparse data with spurious simple expressions | `learner.py:ExpressionSynthesizer`, `model.py:synthesize_world_model` |
| Graph IR compilation | LearnedWorldModel | DomainSpec JSON | maps all slots to global state/derived vars; one grounded action per label (schema name=full label); renders AST | flat variables and grounded actions sufficient; no params/entities | Graph IR mapping schema | derived/action/rule expressions | label semantics, parameter schema, entity structure | compiled wrong model runs faithfully wrong; compile ≠ fidelity | `model.py:compile_graph_ir`, Rust `src/compile.rs` |
| Simulation execution | state/action sequence | next state/reward/terminated/invariants | Rust Reference/Incremental executor; Python `LearnedWorldModel.step` mirror | deterministic sequential transition; effects simultaneous; derived topo | IR semantics | learned expressions | none for representable model | exact execution of wrong/partial model; hidden unrepresented state impossible | `src/exec.rs`, `src/expr.rs`, `model.py:step` |
| Verification | state/plan/model metadata | SAFE/UNSAFE/UNKNOWN comparisons | `QualifiedSimulator`: check stale/contradicted/status/evidence/validated flag; alternatives disagreement; model self-consistency | validated flag/evidence metadata represent reality; model alternatives bound | metadata fields, rule status, self-attested validation | none independent of model (unless caller probes) | content hash linkage; state-condition evidence coverage; independent observations | mutated content can stay SAFE; hidden wrong model accepted; false SAFE | `uncertainty.py:_rule_bad_reason,predict,verify_plan_safe,simulate` |
| Drift detection/correction | observations vs primary model | drift event/class; repaired affected rules | compare primary `LearnedWorldModel.step` to actual outcome; classify acceptance/state/behavioral/semantic; repair only affected action from post-detection evidence | drift is observable on executed action; post-drift evidence sufficient | classes, thresholds, source-sequence filtering | repaired action rules/version | unexecuted mechanisms, hidden behavior | no event until exercised; standalone not integrated into discovery | `drift.py:DriftMonitor.observe, repair_actions` |
| Evidence/memory | transitions | immutable evidence IDs/indices | append-only records, index by action/state/rule, invalidate_rule | run-local provenance sufficient | ID format/fields | evidence records | cross-process persistence, safe executable serializer | no knowledge accumulation; stale evidence per run | `evidence.py:EvidenceStore` |
| Adapter auditor | adapter predictor/env | counterexamples/detection | random/conformance/context-coverage/hybrid probe strategies; stop first mismatch | adapter predictor callable; probes authorized | probe scheduling/heuristics | counterexample sequences | universal equivalence not provable | undetectable unexercised/unobservable defects | `adapters.py:audit_adapter` |
| Transfer/RL | rule library/environment / experiences | candidate model / admitted or quarantined experience | schema mapping, adversarial validation; class1/2/3 engine with verifier option | caller supplies mapping/verifier/correct scope; certificates content bound (not) | class definitions, validation policy | none cross-run persistence | safe model serialization/deserialization; automatic verifier synthesis | without verifier wrong rewards admitted; pickle persistence unsafe | `transfer.py`, `rl.py` |

## Assumptions that recur

1. **Flat observed state is Markov/sufficient** (`model.py` builds only `v0..vN`; no latent vars/history).
2. **Mechanism belongs to a small fixed scalar grammar** (bounded operators/depth; no entity axes/parameter lifting; mod supported by evaluator `expr.py` but never generated by learner).
3. **Sparse consistency is meaningful evidence** (validation is random trajectory consistency, not conditional coverage; model marked `validated` quickly).
4. **Compilation/model consistency equals validity** unless an external independent check is supplied; `QualifiedSimulator` trusts metadata fields and alternative disagreement but not evidence coverage.
5. **Snapshot semantics isolate exploration** — `Explorer.initialize` always calls `adapter.snapshot()`; environments without snapshot capability fail; hidden state must be in snapshot to explore fairly (our diagnostic exposed adapter snapshots full state).
