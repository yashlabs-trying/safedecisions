# Test E — Long-Horizon Reality Fidelity

## Exact learned models (Rust Graph IR engine, unchanged core)

- 6 families × 3 seeds, horizons 1/10/100/1,000/10,000.
- Complete trajectories at every horizon: **18/18 (100%)**.
- Total matched transitions: **180,000/180,000**; zero first errors.
- Native runner: incremental executor on compiled learned Graph IR.

| Horizon | Complete | Runs | Complete % | Prefix accuracy |
|---:|---:|---:|---:|---:|
| 1 | 18 | 18 | 100.0% | 100.0% |
| 10 | 18 | 18 | 100.0% | 100.0% |
| 100 | 18 | 18 | 100.0% | 100.0% |
| 1000 | 18 | 18 | 100.0% | 100.0% |
| 10000 | 18 | 18 | 100.0% | 100.0% |

## Omitted-mechanism stress scenario (filesystem write precondition omitted)

- Previous frozen baseline: partial model produced 99.85% wrong accepted predictions, median first error 3, 0/18 complete; partial false SAFE 3,000/3,000.
- Open-loop corrupted Phase 17 model: first error at step 3 (`write(f0,1)` accepted when read-only), exactly reproducing the latent gap; 1 wrong prediction before detection.
- Adaptive uncertainty: refused the stale/uncertain rule (0 accepted predictions, abstained at step 0 because the stale rule was relevant from the first action), trading coverage for safety.
- Closed-loop detection: detected contradiction at step 3 (`behavioral_drift`), invalidated only `write(f0,1)`, repaired from post-detection evidence while preserving **9** unaffected rules; post-correction matched **83/97** remaining steps (complete=False).

## Partial-model false SAFE stress

- New qualified boundary on 3,000 partial/unvalidated model plans: **0 false SAFE**; all returned UNKNOWN because unvalidated declared rules cannot be promoted to reality-SAFE.
- This is a refusal boundary, not a claim that the partial model became correct.

## Conclusion

Exact short-to-long horizon fidelity is strong when rules are validated. The previous
omitted-mechanism failure remains a real hazard for raw predictions; Phase 17 moves the
guarantee from "model-consistent" to scoped/UNKNOWN/repaired.
