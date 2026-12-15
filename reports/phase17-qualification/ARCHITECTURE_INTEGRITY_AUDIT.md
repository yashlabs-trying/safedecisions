# Architecture Integrity Audit

## Files inspected

`phase17/interaction.py`, `expr.py`, `learner.py`, `model.py`, `exploration.py`, `discovery.py`, `hypotheses.py`, `adapters.py`, `drift.py`, `uncertainty.py`, `evidence.py`, `rl.py`, `transfer.py`, `engine.py`, `integrity.py`, `experimental/phase17/*.py`, reports/phase17/raw and evidence, original REALITY-QUAL evaluator/worlds.

## Construction knowledge audit

- **Generic interaction interface:** `GenericEnvironment`/`InteractionAdapter` expose observations, action labels, execute/reset/snapshot/restore; counters count inspections/observations/resets/snapshots/restores/actions/metadata. New V2 `BenchAdapter` conforms and exposes only authorized interface; hidden full state is snapshotted internally so hidden-state partial observation is fair.
- **General rule primitives:** typed AST (`expr.py`) and bounded candidate expression enumerator (`learner.py`): constants, arithmetic (+,-,*, comparisons), booleans, if-then-else, derived-rule detection, bounded decision-tree fallback. This is a **prior grammar**, not environment-specific.
- **Hardcoded environment names in construction logic:** none found in `discovery.py/learner.py/model.py/exploration.py/uncertainty.py/rl.py`. Environment-specific names/ground truth exist in `phase17/frozen_worlds.py` and `phase17/worlds.py`, which are evaluation fixtures imported by report/evaluation helpers, not by discovery. We verified constructor path imports only generic modules.
- **Predefined action-effect tables / benchmark templates in constructor:** none for frozen benchmarks; `hypotheses.py:activation_hypotheses` contains synthetic activation templates for a research fixture only, not called by `discover_environment`. Independent V2 still exposes that the deterministic expression grammar encodes prior preferences (boolean/conjunction/comparison/affine terms, no modulo, no hidden-state variable, no memory/history state).
- **Hidden ground-truth/oracle access during learning:** constructor receives only adapter observations/actions/outcomes/counters in new benchmark; ground truth lives in evaluator's independent V2 implementation, not imported by `phase17` except tenured fixture modules present in repository. In a clean deployment, `phase17/frozen_worlds.py` and `phase17/worlds.py` should be excluded from the simulator artifact so ground truth is outside simulator filesystem boundary (management gap).
- **Cached knowledge from test environments:** none; each `discover_environment` creates a new `EvidenceStore`/model. `_FAMILY_MODEL_CACHE` exists only in `experimental/phase17/run_qualification.py` (qualification harness), not production constructor.
- **LLM dependencies:** none; no API/network imports; no LLM calls in simulator or qualification. Source uses only stdlib.
- **White-box/grey-box:** `InteractionAdapter.inspect()` can return metadata/source, but `discover_environment` never calls `inspect()`. Independent modes test produced identical results (2/12 success, mean actions 146.3, mean accuracy 73.75% for all three): grey/white information is **unused**. Task condition C therefore does not provide white-box benefit to the simulator.
- **Compilation vs fidelity:** In new V2, 102/120 models compiled but only 56/120 passed 80-step tests; in original Phase 17, both 118/120 constructed and 120/120 compiled means 2 compiled models failed held-out random checks. Compilation is a syntax/translation property and must not be counted as environmental correctness.

## Knowledge-source classification

1. Generic interface: raw observation tuple, action labels (randomized names), reset/snapshot; observed reward/termination/invariants.
2. General-purpose rule primitives: restricted AST, bounded expression enumeration, decision tree.
3. Previously learned mechanisms: none persisted in constructor; `RuleLibrary` transfer exists but not in discovery loop; no curriculum memory.
4. Manually encoded domain knowledge: none supplied by V2 to simulator; prior grammar itself is a manually designed inductive bias (and evaluator-only source text is not accessed). `phase17/worlds.py`/`frozen_worlds.py` fixture rules are evaluator material, not passed to constructor.
5. Automatically discovered mechanisms: compact AST rules per V2 environment; state/rule/evidence logs saved in `raw/v2_full_budget250.json` and `evidence/learned_models_v2.json`.

## Critical measurement/architecture findings

- Phase 17's Test A "exact transition accuracy" uses truth-state resynchronization after every step (`model_matches_world` sets `state=exp_state`), so it measures one-step conditional prediction, not open-loop execution. Independent V2 reports both: resynchronized 56/120 construction success vs strict open-loop 57/120 80-step complete (different schedules/seeds; agreement in count coincidental). Long-horizon open-loop must be reported separately.
- `QualifiedSimulator` treats `metadata["validated"]` and rule status as proof-like; it does not infer hidden unmodeled state, and can accept wrong models at high coverage (hidden-latent accepted coverage 100%, accuracy 83.2%).
- `ExperienceAdmissionEngine` accepts observed/candidate reward and terminal values unless an external verifier is supplied; `admit_simulated` with no verifier admitted a corrupted validated model's wrong prediction as class 2. Independent verification is a caller contract, not built-in.
- `discover_environment` has no persistent memory / two-memory interface and no adapter-validation integration; honeytokens for next architecture are not present.
