# Independent Ablations

Matched case set: 12 V2 environments (2 per category), observation budget 120, same seeds; where a mechanism cannot be disabled via an existing interface we mark it BLOCKED rather than modifying production code.

## Results from `raw/v2_ablation.json`

- **CEGIS refinement/probing (E) vs one-shot deterministic synthesis without refinement (C):** success 3/12 vs 3/12; mean raw 80-step accuracy 71.6% vs 76.8%; mean qualified coverage 78.1% vs 0% (because no-refine models lack `validated=True` and QualifiedSimulator refuses them); mean actions 113.4 vs 47.1; mean wall 1.17s vs 0.22s. Refinement adds ~2.4× actions and qualification eligibility; on this hard subset it did not increase resynced 80-step exact success, and raw accuracy was slightly lower; refinement is mainly needed for validation metadata and counterexample repair, not guaranteed model accuracy.
- **Uncertainty-aware qualification on vs off (full V2):** raw resynced transition accuracy 83.2% at 100% emission; qualified accepted accuracy 96.0% at 81.4% coverage, silent error 4.0% (raw silent error 16.8%). Open-loop all-120: qualified 88.6% at 80.9% coverage (silent 11.4%). Qualification improves precision by abstaining, but leaves high silent error on hidden-latent (100% coverage, 83.2% accuracy) and cannot replace discovery/verification.
- **Competing hypotheses surrogate:** clearing retained rule alternatives after learning (not equivalent to disabling during synthesis/probing) changed mean coverage from 39.1% to 41.7% and accuracy from 36.3% to 35.8% (subset aggregates dominated by unqualified/failing models). The mechanism mainly manifests as extra UNKNOWN on ambiguous states; evidence for discovery benefit is weak on V2.
- **Active vs random exploration (65 visits? budget curve):** at budget 250 active success 16.7% vs random 16.7%; active raw accuracy 83.8% vs 75.1%, active qualified coverage 77.4% vs 68.0%, silent 5.3% vs 5.9%; active modestly better raw/coverage, not success in this hard subset. Full budget curve in `v2_budget_curve.json`.
- **Adapter validation disabled/isolated ablation: BLOCKED** — `discover_environment` has no hook to run/disable `adapters.audit_adapter`; auditor is a separate module. Adapter falsification studied in ADAPTER_FALSIFICATION.
- **Transfer disabled: BLOCKED** — RuleLibrary/transfer not integrated into `discover_environment`; no config flag. Memory curriculum shows no warm-started benefit.
- **Correction disabled: BLOCKED** — DriftMonitor/repair not integrated into discovery; no config flag. Dynamic-change/correction tested separately in LONG_HORIZON/DATA_EFFICIENCY; DriftMonitor detects contradictions but automatic discovery does not repair.
- **Optional LLM:** none implemented/enabled; no LLM calls anywhere.

## Interpretation

Mechanisms with demonstrated value: active exploration (modest), validation/qualification boundary (accuracy at coverage cost), independent adapter auditing (isolated). Mechanisms without demonstrated pipeline benefit or unisolatable: competing-hypotheses retention net coverage loss on V2, refinement does not improve raw exactness on hard V2, transfer/correction/memory absent. Ablations are partially BLOCKED by lack of configuration hooks—an engineering finding for API V1.
