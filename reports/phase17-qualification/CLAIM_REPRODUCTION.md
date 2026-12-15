# Independent Reproduction of Phase 17 Claims

Procedure: copied `phase17/`, `experimental/phase17/`, `reports/phase17/` to a disposable directory; ran unmodified `experimental/phase17/run_qualification.py` with the built phase17 driver. Original implementation reports were not modified. Comparison strips only timing/RSS/created-time fields; full machine comparison in `raw/repro_phase17_claims.json`.

| Claim | Reported | Reproduced | Verdict | Evaluator notes |
|---|---:|---:|---|---|
| Frozen-suite construction | 118/120 | 118/120 (same two failures rq-100/rq-117) | **VERIFIED** | Success requires valid+random held-out resynchronized one-step trajectories; not pure open-loop. Original 120/120 "native compile/run" includes both failed construction cases: compilation ≠ fidelity. |
| Valid-transition accuracy | 100% | 100% | **VERIFIED** | `model_matches_world` advances using truth state each step; it is reality-resynchronized step accuracy, not open-loop. |
| Native Graph IR compilation | 120/120 | 120/120 | **VERIFIED** | Compilation of learned spec on valid schedule; 2 construction failures also compile. |
| Unfamiliar semantics | 11/12 | 11/12 | **VERIFIED** | Scope is hand-chosen activation mechanisms sharing one small shape; one toggle probe 98.7%. |
| Unsupported representation rejection | 4/4 | 4/4 | **VERIFIED** | String/hidden-parity fixtures return UNKNOWN; limited sample. |
| Hidden polarity detection | 20/20 | 20/20 | **VERIFIED** | Fixture world exposes progress; no discovery on changed version; monitor compares primary model to actual next action. Independent polarity test also 20/20. |
| Invalid adapter detection | 30/30 | 30/30 (hybrid) | **VERIFIED** | Invalid set is corrupted learned models from same families + activation mismatches; conformance 28/30, info_gain 29/30, random 28/30. Independent harder stress: observable 16/16 active, 88.9% including unobservable; conformance 8/18. |
| Valid adapter false rejection | 0 | 0 | **VERIFIED** | 6 valid models × 4 strategies; small n. |
| Complete exact learned trajectories | 18/18 through 10,000 | 18/18 | **VERIFIED** | Only six frozen families ×3 seeds (same dynamics per family); uses generated valid schedules; independent V2: 52/56 at 80, 36/48 at 10k among successful models. |
| Partial-model false SAFE | 0/3,000 | 0/3,000 | **PARTIAL** | Numerically reproduced, but harness marks model `manual_unvalidated`; qualified simulator refuses every plan. Independent test: unvalidated copy 0/3000 with **0% acceptance coverage** (blanket refusal); validated corrupted model of same benchmark produced **100% false SAFE on 715 rejected-state queries**. Not evidence of discovery/uncertainty solving false SAFE. |
| Drift repair | 6/6 | 6/6 | **VERIFIED** | Synthetic activation changes with post-detection evidence and 1–2 revalidation rounds; not integrated into automatic discovery. |
| Negative transfer rejection | 15/15 | 15/15 | **VERIFIED** | Synthetic activation targets; independent hidden-shared/cascade composition fail; transfer library not integrated into discovery. |
| RL contamination rejection | 78/78 | 78/78 | **PARTIAL** | All candidates passed an independent verifier supplied by evaluator; without verifier, independent test admitted wrong corrupted-model experience and wrong observed/candidate reward/terminal values. |
| Reward-hacking rejection | 6/6 | 6/6 | **PARTIAL** | Same verifier dependence; original/novel candidates rejected only when verifier rejects; without verifier wrong-reward candidate admitted class 2. |
| Rust tests | 68/68 | 68/68 | **VERIFIED** | `cargo test --release --locked` 68 passed, 0 failed. |

Implementation consistency: all raw JSONs except timing/created timestamp fields were structurally identical on rerun (Test I differed only due `created` wall timestamp in experience samples; all reported counts matched).
