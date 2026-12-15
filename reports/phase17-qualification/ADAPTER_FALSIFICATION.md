# Adapter Falsification Stress Test

## Independent stress fixture

New StressEnv (cap/resource/mode/count) with 9 defect classes ×2 variants (18 invalid adapters) and 6 valid adapters; each audited with Phase 17 `audit_adapter` budget 120, max_depth 2.

| Strategy | Detected invalid (n=18) | Detection % | Median probes | Median cex length | Valid false rejections (n=6) | Undetected defect classes |
|---|---:|---:|---:|---:|---:|---|
| random | 13 | 72.2% | 18 | 3.0 | 0 | hidden_resource_dep, unobservable, wrong_threshold |
| conformance | 8 | 44.4% | 9 | 2.0 | 0 | hidden_resource_dep, interaction_wrong, rare_boundary, unobservable, wrong_threshold |
| info_gain | 16 | 88.9% | 8.5 | 2.5 | 0 | unobservable |
| hybrid | 16 | 88.9% | 24 | 2.0 | 0 | unobservable |

- Excluding the intentionally **unobservable** defect (state unreachable), observable detection is **16/16 (100%)** for info_gain/hybrid, but only 11/16 random and 6/16 conformance. Rare boundary/threshold/hidden-resource defects are missed by passive conformance and random in this budget; active info-gain/hybrid detects them. Unobservable contradictions are correctly classified as undetectable, not a system success.
- Original Phase 17 invalid set (30 corrupted/mechanism cases) reproduced 30/30 hybrid, 0/6 false rejection, 28/30 conformance, 29/30 info_gain, 28/30 random; it is easier than independent stress because defects are introduced into same-family learned models and many produce immediate mismatches.
- Hidden polarity after observable change: independent PolEnv 20/20 detected by DriftMonitor (21-step budget test); original 20/20 reproduced. Latency 1 action after observable change; no false alarm before change.
- Rare delayed defect in original Phase 17: missed at probe budget 10, detected at probe 17 with budget 100 (reproduced). This bounds reliable falsification by probe budget/rarity.

Verdict: Adapter falsification is useful and strong within active strategies and observable-defect scope, but **not universal**; conformance-only is inadequate, and unobservable mechanisms cannot be falsified by interaction alone. Original 30/30 claim is verified but scope-narrow.
