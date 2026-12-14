# Knowledge Transfer and Drift — Tests H and I

## Test H: transfer (`results/test_h_transfer.json`)

Targets varied by numerical parameter, dependency count, entity/action interface, or deliberately incorrect prior. Source query logs/models came from prior Test A learning; **prior acquisition cost is excluded from per-target latency** (source learning cost in Test A: 826 actions for `fs_v1_cap3`, 1,114 for `sw_v1_require_config`, 305 for `sm_hidden_after_three`). Compared: A scratch L*; B native `run_adaptive_Lsharp(references=[source_model])`; C native L* `samples` = source traces compatible with target alphabet; D research-only filtered component traces (shared actions). All target runs bounded at 20,000 actions / 8 s.

| Scenario (source → target) | Change | Scratch actions / acc | Adaptive L# reference actions / acc | L* source samples actions / acc / abort | Component samples actions / acc |
|---|---|---:|---:|---:|---:|
| fs cap3 → cap5 | capacity threshold | 1,458 / 1.000 | **702 / 1.000** (51.9% lower) | 57 / **0.770** / NonDeterminismError | 1,440 / 1.000 (1.2% lower) |
| SWE 1 dep → 2 deps | dependency count | 2,062 / 1.000 | **1,163 / 1.000** (43.6% lower) | 3 / **0.847** / NonDeterminismError | 1,954 / 1.000 (5.2% lower) |
| FS 1 file → 2 files | entity/action interface changed | 20,000 / None / budget abort | **11,574 / 1.000** (made previously budget-infeasible target learnable) | 50 / None / NonDeterminismError | 50 / None / NonDeterminismError |
| hidden threshold 3 → 7 (stale source) | deliberately wrong prior | 42 / 0.994 | 29 / 0.994 (no accuracy gain; both underfit) | 24 / 0.994 | not run |
| SWE require-config → no-config (stale source) | deliberately wrong prior | 1,272 / 1.000 | 723 / 1.000 (43.2% lower) | 103 / **0.962** / NonDeterminismError | 1,164 / 1.000 (8.5% lower) |

Findings:

- **Native transfer mechanisms**: `adaptive_Lsharp` reference models and L* `samples` cache. Adaptive L# consistently reduced real actions by **42–52%** on compatible/renamed targets (1.44×–1.78× observation reduction; below the 2× target except for making the budget-infeasible two-file target solvable). It also tolerated/benefited from a stale reference on the SWE target (no accuracy loss) and preserved exact results.
- **Naively reusing cached observations is hazardous**: feeding source samples into L* caused native `NonDeterminismError` within 3–103 actions whenever source and target observations differed for the same cached word. In the hidden-threshold stale-prior case the weak oracle still accepted the underfit 1-state model; cached samples did not fix the missing hidden states. `CacheSUL` trusts cached prefixes without revalidating the real SUL (`SUL.py:144`).
- **Component reuse (research extension)**: filtering source traces to manually designated unchanged actions gave negligible savings (1–8%) or also hit cache conflicts on changed interfaces. AALpy has **no decomposition into reusable local rules/components**; no native compositional transfer framework was found. `run_Lsharp` supports `samples`; `run_adaptive_Lsharp` supports `references` and `samples`; ordinary observation caching must not be presented as transferable intelligence.
- Zero-shot source accuracy on targets was not enough; correctness requires conformance testing even with transfer.

**Qualification status:** transfer observation reduction 2× **FAIL/PARTIAL** (1.44×–1.78× on compatible parameter/dependency shifts; enables a previously unsolved target), negative transfer confirmed for raw sample caching (**REJECT** raw cross-environment sample reuse; **ADOPT/ADAPT** reference-based Adaptive L# with revalidation).

## Test I: drift (`results/test_i_drift.json`)

After learning exact-looking models, environments changed in seven ways. Conformance used six oracles × 3 seeds at 250 real-action budget. Relearning from scratch and adaptive L# with the old model as reference were compared after change. No native incremental update/drift-adaptation algorithm exists in AALpy; adaptive reference reuse is the closest native mechanism.

| Drift scenario | Source model accuracy on changed env | Conformance detection | Mean actions to cex | Scratch relearn actions | Adaptive-reference actions / reduction / accuracy | Interface mismatch |
|---|---:|---:|---:|---:|---:|---|
| polarity flip (reproduced SafeDecisions failure) | 0.389 | 1.00 | **1.94** (min len 1 `inc`) | 621 | 398 / 35.9% lower / 1.000 | none |
| hidden threshold 3→5 (new hidden states) | 0.929 | 1.00 | 10.72 | 573 | 407 / 29.0% lower / 1.000 | none |
| resource capacity threshold 2→3 | 0.000 | 1.00 | 2.00 | 10,155 | 3,828 / 62.3% lower / 1.000 | none |
| added precondition in SWE `run_tests` | 0.958 | 0.833 | 58.60 | 1,114 | 644 / 42.2% lower / 1.000 | none |
| new output field `protocol` | 0.000 | 1.00 | 1.50 | 360 | 256 / 28.9% lower / 1.000 | none |
| removed action `delete(f0)` | 1.000 (invisible!) | **0.00** | none | 601 | 345 / 42.6% lower / 1.000 | detected: `['delete(f0)']` |
| modified transition (new files read-only) | 0.658 | 1.00 | 2.33 | 882 | 415 / 52.9% lower / 1.000 | none |

- **Detection**: existing-model conformance checks detected 6/7 drift classes at 83–100% per-oracle attempt rate; aggregate conformance-only detection across scenarios was 5.833/7 ≈ 83.3%, **below the 90% target**. Removed actions are completely invisible to AALpy oracles because the oracle alphabet is taken from the current SUL; only explicit action-interface comparison catches them. With interface comparison added, combined detection is 7/7 = 100% (PASS with an explicit interface-drift guard).
- **Latency / exposure**: stale models produced wrong predictions before detection (polarity model accuracy 38.9% on changed env, first error around step 4 in Test F; new outputs 0%; resource threshold 0%; modified transition 65.8%). Conformance detected local output/polarity changes in ~1.5–2.3 actions; precondition drift took ~58.6 actions; hidden threshold addition ~10.7.
- **Relearning**: scratch relearning costs ranged 360–10,155 actions (resource threshold was expensive); adaptive reference reuse cut actions by 29–62% and always reached 100% accuracy. There is no partial local repair: even “adaptive” reuse runs a full learning pass over a reference.
- **Periodic revalidation cost**: a 250-action conformance check per drift scenario (six oracles × seeds) caught most changes; operational cost is modest per check, but must be run with a declared interface diff and multiple oracles. Naive reuse of pre-drift cached samples in L* under polarity drift caused `NonDeterminismError` after **1 real action** and returned a model with only **0.403** held-out accuracy — stale sample cache is unsafe under drift.

**Qualification status:** hidden-change detection 90% **PARTIAL** (conformance-only 83.3%, combined with interface diff 100%); adaptive reference reuse substantially lowers relearning cost (**ADOPT/ADAPT** with revalidation); no native incremental drift update (**REJECT** claim of incremental-only update); stale sample reuse **REJECT** for drift.
