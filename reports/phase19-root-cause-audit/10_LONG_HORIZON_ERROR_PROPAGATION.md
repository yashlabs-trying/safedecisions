# 10 — Long-Horizon Failure Causes and Error Propagation

Raw `raw/diag_error_propagation.json`; traces in `traces/`.

| Environment | Status | matched/250 | first error step | first-error state-action observed? | downstream errors no resync | errors after single state resync | fraction downstream direct consequence |
|---|---|---:|---:|---|---:|---:|---:|
| dep_chain | SUPPORTED_WITHIN_SCOPE | 250/250 | none | exact=None, action=None | None | None | None |
| mode_routes | UNKNOWN | 0/250 | 0 | exact=None, action=None | None | None | None |
| cascade_gate | SUPPORTED_WITHIN_SCOPE | 250/250 | none | exact=None, action=None | None | None | None |
| hidden_counter_effect | SUPPORTED_WITHIN_SCOPE | 240/250 | 28 | exact=4, action=41 | 9 | 10 | 0.0 |
| mod_advance | SUPPORTED_WITHIN_SCOPE | 160/250 | 4 | exact=0, action=36 | 89 | 86 | 0.033707865168539325 |
| coupled_counters | SUPPORTED_WITHIN_SCOPE | 79/250 | 11 | exact=0, action=34 | 170 | 240 | 0.0 |
| entity_permissions | SUPPORTED_WITHIN_SCOPE | 209/250 | 63 | exact=0, action=8 | 40 | 41 | 0.0 |
| sqlite_unique | SUPPORTED_WITHIN_SCOPE | 89/250 | 19 | exact=0, action=24 | 160 | 161 | 0.0 |
| threshold_alarm | SUPPORTED_WITHIN_SCOPE | 248/250 | 59 | exact=0, action=39 | 1 | 4 | 0.0 |
| delayed_visible | SUPPORTED_WITHIN_SCOPE | 246/250 | 101 | exact=0, action=46 | 3 | 4 | 0.0 |
| trigger_rebind | SUPPORTED_WITHIN_SCOPE | 250/250 | none | exact=None, action=None | None | None | None |

## Findings

1. **Not runtime/numerical/chaotic propagation:** exact GraphIR oracle executes 1000/1000; Rust tests68/68; on strict-open-loop failures, resynchronizing model state once at first error does **not** restore accuracy (errors_after_single_resync equal or greater); direct-consequence fraction ≈0. Model transition rules are locally wrong on many later states.
2. **First-error (state,action) usually unobserved in discovery evidence:** exact_state_action_observed=0 for mod_advance, coupled_counters, entity_permissions, sqlite_unique, threshold_alarm, delayed_visible; hidden_counter_effect observed 4 times yet learned wrong rule. This separates exploration coverage failure from rule synthesis/model-selection failure.
3. **Missing vs incorrect mechanism:** hidden class lacks latent state representation (missing mechanism); mod/coupled/entity/sqlite/threshold/delayed had an observable-state model present but inferentially wrong local rule/precondition/effect. Both originate before simulation.
4. **Predictability:** unobserved condition states should have yielded UNKNOWN/refusal; `metadata.validated`/QualifiedSimulator did not require state-condition coverage. Even observed hidden_counter conflict state-action did not prevent SUPPORTED acceptance.
5. **Drift:** dynamic `step_change_hidden` returns UNKNOWN/fails at step1; `trigger_rebind` can fail late (first error dynamic steps 8/61/74/474 in Phase17-Q) when hidden/versioned behavior changes. Separate version/drift revalidation gap.
6. **Central question:** If unfamiliar environment construction were solved, would the current simulator execute correctly for 80/1,000/10,000 steps? For deterministic representable rules in GraphIR, **yes** (exact injected 8/8 ×1000/1000; Phase17 exact controls 18/18×10,000). Exceptions needing separate representation: hidden/latent state (not representable by visible tuple without state augmentation) and dynamic drift/version changes (need persistent version/drift monitor). Not an execution-core limitation.
