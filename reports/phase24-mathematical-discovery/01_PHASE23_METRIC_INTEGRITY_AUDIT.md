# Phase 23 Metric Integrity Audit (completed before Phase 24 comparative claims)

## Verdict
The reported Phase 23 numbers **15/24 strict1000** and **4/20 hidden strict1000 are different concepts and denominators**, and the sealed Phase 23 benchmark also contains role/variability errors. Raw records were independently recomputed from `reports/phase23-truth-maintenance/raw/sealed23_results.json` for configuration D at budget 500. Audit artifact: `raw/phase23_metric_integrity_audit.json`.

## Recomputed D/B500 breakdown
| Concept | Count |
|---|---:|
| Total environments | 24 |
| Hidden-scope environments | 20 |
| Complete prediction trajectory at 80 / 1000, all envs | 15 / 15 |
| Controls complete 1000 | 2 / 2 |
| Hidden envs complete 1000 without validated latent discovery | 9 / 20 |
| Genuine hidden discovery (validated latent + complete80) | 4 / 20 |
| Genuine hidden strict1000 | 4 / 20 |
| Validated latent discovery, hidden | 4 / 20 |
| Hidden strict1000 with validated latent | 4 / 20 |
| Accuracy / coverage / hallucination | 76.112% / 85.521% / 11.001% |
| False-SAFE count | 2,258 |
| Ambiguous zero-false-SAFE (whole-model refusal) | 0 / 2 (0 / 2) |
| Reported `correct_refusal_amb` for H/I | 2 / 2 (scoring artifact) |

15 = 4 genuine hidden + 9 hidden-scope complete trajectories without validated latent discovery (wrong/partial proxies and vacuous worlds) + 2 negative controls. 4/20 is genuine hidden mechanism recovery. A completed trajectory was never counted as genuine hidden success by `strict1000_genuine`, but the aggregate report conflated `complete1000=15/24` with hidden strict success.

## Benchmark and scoring defects found
1. `GENUINE` in `phase23/run_phase23.py` requires `validated_latent_discovery`, non-empty latent vars and complete80; `construction_success` is merely complete80 regardless of latent recovery or correct proxy. `strict1000_genuine` requires genuine80 + complete1000.
2. Holdout variants rename roles inconsistently with `_step` handlers:
   - `q_mono_ho` roles `inc/redeem`; handler expects `add/claim` -> all actions reject; vacuous 1000-step completion.
   - `q_coupled_ho` roles `make/take/clear`; handler expects `prod/consume/flush` -> all reject; vacuous completion.
   - `q_timer_ho` uses `arm`; handler expects `start`; reset/tick are partially vacuous, allowing proxy completion.
   - `q_mod_ho` uses `turn`; handler expects `rot`; only some behavior active.
   - `q_res`/`q_txn` hide 0 variables despite declared hidden category: `observe_n` equals full state length.
3. Ambiguity metric artifact: `correct_refusal` is true for H/I solely because `uncertainty_reason` is set, although wrong accepted predictions are still emitted. Independent whole-model refusal and zero-false-SAFE are both 0/2. Master report's residual false-SAFE note was correct; `correct_refusal` should not be quoted as safety success.
4. `verification_stage_actions` metric is always 0 in Phase23 while `phase23_verification_actions` records 68 etc; use latter for overhead.

## Persistent adapter memory audit
Phase 23 memory was **inert**:
- `phase23/run_phase23.py` never passes `memory=` to `construct_phase23`; every run uses `None`.
- `engine23.py` only stores `self.memory`, sets `use_memory`, and initializes counters; no read/write/retrieval/challenge/adaptation/persistence code.
- `phase23_memory_hits`/`phase23_memory_transfers` are never incremented.
- No snapshots, curriculum, negative transfer or revocation instrumentation exists.

## Audit consequences for Phase 24
Use clean new Phase 24 benchmark generators with role-handler asserts, hidden-state length checks and active-mechanism tests. Freeze denominator definitions before results: complete trajectory vs exact latent mechanism recovery vs observable prediction accuracy. Count only genuine hidden mechanism recovery for hidden targets. Treat `correct_refusal` only as zero emitted accepted predictions / explicit whole-model abstention, never uncertainty metadata alone. Implement persistent memory with cross-process, independently observable traces before claiming transfer.
