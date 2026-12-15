# Phase 20 — Adversarial Environment Construction Experiment

This directory contains the Phase 20 experiment deliverables, frozen implementation record, raw evidence, traces and reproduction instructions.

## Quick verdict

- **Aggressive rule falsification (B)** is the only mechanism with a clear positive marginal effect, mainly at sparse budgets (10–25 real actions): better held-out and strict-open-loop accuracy, lower hallucination, and more construction successes. At budget 100 it reaches equal overall success with fewer real actions. It is not uniformly better (`produce`/`craft` regressions due non-monotonic re-synthesis and reward overfit).
- **Cross-rule interrogation (C)** improves hidden-insufficiency detection and lowers hidden hallucination, but costs action budget, lowers useful coverage/accuracy vs B, and does not improve construction success.
- **Whole-environment adversarial testing (D)** finds the most contradictions and slightly improves precision, but adds cost and regresses one held-out success (`grid` reward formula); it does not improve construction success.
- **Hidden-state discovery is not solved**: `hidden_state_discovered = 0`; hidden construction success is 0 at every budget/config. New mechanisms only detect missing state (especially C/D) or avoid whole-model refusal (B).
- No blanket refusal: B/C/D have zero all-refusal runs, primary success requires full useful coverage + exactness, and no correct final action rule was incorrectly rejected under the measured definition.

## Files

| File | Contents |
|---|---|
| `ARCHITECTURE.md` | Worktree/commit isolation, benchmark worlds, A/B/C/D mechanisms, budget/cost separation, metric definitions |
| `COMPARATIVE_RESULTS.md` | Overall and held-out benchmark tables, per-category results, budget effects |
| `ACCURACY_VS_COVERAGE.md` | Accuracy/coverage/precision/hallucination tradeoffs and refusal audit |
| `DATA_EFFICIENCY.md` | Success-versus-budget curves, real actions/observations/resets, stage costs, CPU/memory |
| `FAILURE_TRACES.md` | Selected failure and success traces with learned rules and errors |
| `ROOT_CAUSE_ANALYSIS.md` | Answers to mechanism-effect questions and remaining bottleneck |
| `FINAL_ADOPTION_VERDICT.md` | Per-mechanism adoption verdict, conditions and next experiment |
| `REPRODUCTION.md` | Exact commands, freeze hash verification, file layout |
| `raw/freeze.json` | Frozen commit, file SHA-256 hashes, command, benchmark counts |
| `raw/phase20_results.json` | 384 complete raw run records + summaries + manifest |
| `raw/phase20_summaries.json` | Aggregated summaries by config/budget/split/category |
| `traces/*.json` | Compact extracts for six diagnostic traces (full records in raw results) |

## Code (frozen commit `9733750`)

- `phase20/worlds.py` — 24 benchmark worlds, black-box observation adapter and manifest generator.
- `phase20/mechanisms.py` — B/C/D probes, status gating, re-synthesis, stage runner.
- `phase20/evaluate.py` — independent truth-resynchronized and strict-open-loop evaluation.
- `phase20/run_experiment.py` — controlled 4-configuration × 4-budget runner and summaries.
- `phase20/benchmark_manifest.json` — frozen 24-env metadata (12 dev / 12 held-out).
- Production `phase17/` and Rust core unchanged; no runtime LLM/GPU/paid API calls.
