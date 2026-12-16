# Knowledge Accumulation Audit
## Why Phase24/25 accumulation failed — full lifecycle trace
Lifecycle: discovery → validation → pattern extraction → storage → retrieval → adaptation → revalidation → application → knowledge update.
- **Phase24 curriculum:** 100 training/20 heldout; C_memory transient +1 hidden at10/25 then gone by50/100; B_cache/D flat; memory stats grew but success flat. Root: parameter/schema priors too coarse/random labels prevent exact reuse, and task solutions already fit generic template; memory did not alter search enough. Exact per-checkpoint data in `phase24/raw/curriculum_results.json`.
- **Phase25 engine-level math curriculum (`math_curriculum_results.json`, audit `memory_lifecycle_audit.json`):** 300 training records across A_cold/B_math/C_adversarial =58 timeouts per method (174/300 total), spatial_fit_success0, memory_written0 on training because engine memory hooks run after `super().run()`; when baseline construction times out at2s before returning, no pattern reaches storage. Checkpoint results flat 7/20 construction,35% accuracy,13 timeouts. **Root cause of zero writes: hook placement/timeout, not deliberately inert.**
- **Direct math-adapter controlled experiment (`math_adapter_transfer.json`, `audit_memory.py`):** memory lifecycle is fully exercised:100 writes,20 promotions to Memory A,320 retrievals/challenges,115 accepted,5 rejected,11 adaptations,5 adversarial revocations over checkpoints; support prior used14–15/20 holdout affine envs; mean fit time ~1.6→1.4 ms (~10–12% faster). **But heldout success is flat 15/15 affine and0/5 changed-semantics across all checkpoints; cold alone already solves affine at60 obs.** Transfer does not improve success or reduce observations; only modest computation.

## Controlled five-condition test (`raw/memory_lifecycle_audit.json`)
| Condition | Success/20 | Affine/15 | Changed-sem/5 | Prior used | Fallback | Memory stats highlights |
|---|---:|---:|---:|---:|---:|---|
| Empty memory (cold) | 15 | 15 | 0 | 0 | 0 | none |
| Manually supplied correct support | 15 | 15 | 0 | 15 | 5 | per-env oracle support; no success gain |
| Automatically learned memory | 15 | 15 | 0 | 14 | 6 | writes100, retrievals/challenges320, accepted100, rejected6, promotions26 |
| Incorrect transferred memory | 15 | 15 | 0 | 0 | 20 | wrong support always rejected; fallback saves |
| Partially correct transferred memory | 15 | 15 | 0 | 2 | 18 | mostly rejected; fallback solves |

## VERDICT
Bottleneck is **not storage/retrieval/adaptation mechanics** (those work and are independently evidenced) and not primarily learning of new mechanisms; it is **task ceiling + evaluation design**: the transfer math tasks are already solved cold by the Spatial fixture, so reuse can at best save ~10% fit time; on symbolic/guarded tasks where cold fails, memory has no correct structures to store because discovery fails (timed out/unsupported), and stored parameter/schema priors are too weak to help. Misleading transferred patterns are rejected; no harmful contamination observed in direct test. **Knowledge accumulation is not demonstrated, and current curriculum cannot demonstrate it even if memory worked perfectly unless heldout tasks require/benefit from prior structure (new coefficients where low-budget cold fails, or compositions).** Need a curriculum with genuinely hard cold-start tasks, memory structures that are necessary given observations, and memory hooks before timeout/correct validation lifecycle.
