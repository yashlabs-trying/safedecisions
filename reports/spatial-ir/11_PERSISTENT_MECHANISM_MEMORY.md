# Persistent Mechanism Memory

## Two-memory + state separation (`spatial-ir/crates/spatial-ir/src/memory.rs`)
- **Permanent mechanism memory** (`PermanentMemory`): validated mechanisms with structural key (family/kind/inputs/derivatives/equations/guard/effects/parameter names+units, parameter values stripped), fingerprint, status (`validated`/`challenged`/`deprecated`), evidence ids, dependencies, observations_required, heldout_error, reuse_count, challenged_by, and per-environment parameter cache entries.
- **Adaptive mechanism memory** (`AdaptiveMemory`): observations (including `synthetic` flag), unknown mechanisms, competing explanations, counterexamples with predicted/observed discrepancy, unresolved parameters, environment exceptions.
- **Persistent world state** (`WorldStateStore`): world name/IR version/backend/time/`SimState` saved separately with `reality_assisted_corrections` field. `MemoryStore` serializes permanent/adaptive/state together but logically separate; a mechanism never stores current position/velocity/mass.

## Promotion, reuse and invalidation rules
- `promote()` requires a matching validation certificate (mechanism id/version/fingerprint), non-empty certificate evidence ids, non-empty validated_against, and at least one documented limitation; otherwise error.
- New version with same id deprecates old validated version (history retained).
- Parameter cache lookup requires matching validated environment signature; cache hit increments reuse_count. Structural-key lookup ignores challenged/deprecated records.
- Counterexample lowers status to `challenged` and prevents automatic reuse until revalidated.
- Stale-certificate audit recomputes fingerprints; content mutation after certification is detected.
- Tests (`raw/memory_tests.txt`, `evidence/memory_tests.txt`): **4/4 passed** — promotion requirements, parameter cache/counterexample invalidation, stale certificate/version deprecation, world-state separation + JSON persistence reload.

## Observation-efficiency ablation
Synthetic damped-oscillator structure with 8 varied (k,c) parameter sets, budgets 50/100/250:
- Cold discovery succeeded 8/8 at all three budgets (weak-form pipeline is already sample-efficient on this simple 2-state linear structure).
- Cached-structure coefficient fitting succeeded 8/8 with mean time ~0.75–0.80 ms vs cold ~4.1 ms (**~5.3–5.6× faster construction**), no accuracy loss.
- **No observation-efficiency gain demonstrated** in this test; previous Phase 17 finding that simple parameterized caching captures interaction-efficiency gains applies to its symbolic interaction setting, not automatically to this physics pipeline. We did not integrate Stitch or a more complex cache.

## Limits
No cross-environment parameter transfer without signature match; no fuzzy environment similarity; no automatic revalidation workflow after challenge (manual API); memory promotion currently requires caller-supplied certificate (no built-in independent verifier); mechanism library is small.
