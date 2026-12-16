# Mathematical Adapter Transfer
## Integrated mathematical memory
Phase25 extends the functional Phase24 JSON persistent store to mathematical structure reuse (`engine25._math_memory_retrieve/_write`, `phase25/math_adapter_transfer.py`). Patterns store schema (n_obs/n_actions/obs types), a Spatial IR feature-support signature (encoded in the mechanism key), numeric coefficients, evidence counters, counterexamples, verification status; retrieval supports schema/family match, challenge, re-estimation on fresh observations, accept/reject/revoke/promotion. Memory A/B/runtime separation and cross-process persistence are inherited from Phase24 and independently proven there (`phase24/raw/memory_functional_test.json`).

## Dedicated math-adapter experiment (direct Spatial bridge + persistent memory)
Setup: 100 affine difference training environments (varied action-specific linear maps/offsets/initial states), 20 independent holdout envs = 15 unseen-parameter affine +5 changed-semantics nonlinear same-schema environments. Training budget 80 real actions; holdout budget 60; checkpoints after 0/10/25/50/100 previous envs; per-env isolated memory copy on holdout evaluation. Cold vs math memory (soft revalidation) vs adversarial memory (immediate revocation).

| Checkpoint | Method | Affine success | Changed-semantics success | Prior support used/20 | Mean fit time (s) |
|---:|---|---:|---:|---:|---:|
| 0 | Cold | 15/15 | 0/5 | 0 | 0.00164 |
| 0 | Math memory | 15/15 | 0/5 | 14 | 0.00139 |
| 10/25/50/100 | Cold | 15/15 | 0/5 | 0 | 0.0016–0.0019 |
| 10/25/50/100 | Math memory | 15/15 | 0/5 | 15 | 0.0014 |
| 10/25/50/100 | Math+adversarial | 15/15 | 0/5 | 15 | 0.0014 |

- Memory lifecycle is active and meaningful at final checkpoint: 100 writes/promoted patterns (20 Memory A promotions), 320 retrievals/challenges on holdout copies, 115 accepted, 5 rejected, 11 adaptations; adversarial method revokes all 5 misleading changed-semantics priors (5 revocations vs 0 soft). Training fit succeeded and wrote 100 patterns; no identical environment memorized as success (holdouts have distinct ids/seeds/coefficients and changed semantics).
- Prior support is reused 15/20 holdout affine envs and refitting re-estimates coefficients; fit time is ~10–12% lower (1.6→1.4 ms), **not** a 2×/5× observation efficiency gain. Affine success is identical cold vs memory (15/15) because the Spatial IR feature library/STLSQ already solves these simple systems at this budget; changed-semantics nonlinear environments remain unsolved (0/5) and memory does not help.
- **Negative transfer handling:** all 5 changed-semantics envs retrieve a misleading affine support, it fails exact validation, and is rejected; adversarial revokes it immediately; soft memory records rejection but keeps pattern (possible repeated challenges). The bad prior did not contaminate final predictions because revalidation blocks use, but no env was solved and repeated retrieval cost was not quantified beyond challenge counts. Negative-transfer detection at 90% target is **UNPROVEN** (controlled 5/5 misleading priors rejected in this experiment, but small n and same-schema family only).
- **Engine-level main benchmark memory** (configs H/I) used blank isolated per-env stores in Group1/Group3; no prior transfer occurred there. H/I metrics differ from G only via certificate/uncertainty abstention and small hybrid interactions (Group1 H/I genuine17 vsG18, hall19.3% vs28.0%, coverage77.4 vs91.4; Group3 H/I gen5 vsG6, hall29.7% vs36.5%, coverage62.7 vs75.7). **No success or efficiency gain from persistent math memory is demonstrated in the main benchmark; direct transfer shows structure reuse works mechanically with modest compute savings.**
