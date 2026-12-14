# Unknown World Discovery — Test A

## Setup

Independent 36-instance suite (`environments/suite.py`): six families × six instances. Six frozen REALITY-QUAL `World` implementations (copied verbatim and hash-recorded: `sha256 3854d8162e4dae9c443762060da98c76030db02abc70ea98c8feb2e2533a551e`) plus 30 lightweight parameterized variants covering state machines, filesystems, databases, software systems, resource management and distributed workflows. Frozen datasets were not modified.

All instances hide ground-truth transition code behind `reset()/available_actions()/step()/observe()`. The research bridge `EnvSUL` maps `pre→reset`, `step→step` and `post→no-op`; output symbols are canonical JSON strings. **Action alphabet, observation representation, state abstraction and reset semantics are manually supplied.** No native action discovery, parameter grounding, or state abstraction exists. Our bridge contains no domain transition rules; the manual action/observation design counts as a manual adapter/interface limitation.

Primary condition: L* (`cex_processing='rs'`, caching on), `StatePrefixEqOracle(walks_per_state=3, walk_len=8)`, seed `20261214`, per-environment limit 20,000 real actions / 8 s / 40 learning rounds. Strict 3,000-action condition also archived (`results/test_a_world_construction_b3000.json`).

Reproduce: `PYTHONPATH=. python experiments/exp_a.py` from `research/aalpy-eval/`.

## Results (`results/test_a_world_construction.json`)

- 36 instances: **18 completed** (returned a hypothesis without abort, all 18 ≥95% held-out accuracy, 18 ≥99%), **19 models available** (including one budget-aborted partial model with ≥99% held-out accuracy), **19 models ≥95% held-out predicted-behavior accuracy** (100 episodes × 30 steps = 3,000 predictions each).
- Strict 3,000-action run: 13/36 completed/model available (all 13 accurate ≥95%).
- On the finite-small tag: 18/29 completed (19 have a usable model); on the pragmatic supported scope (finite-small and alphabet ≤ 8, n=22): **17/22 = 77.3% achieve ≥95% accuracy; 16/22 complete** — narrowly below the 80% construction target. Across all 36 instances only **19/36 = 52.8%** yielded a high-accuracy model.
- Runtime/action totals for all 36: 7.17 s wall across runs, 397,526 real actions, 66,305 resets, 65,535 logged learning queries; completed-18 subset: 1.05 s total, 57,508 real actions, mean 3,195 actions/env, median 0.023 s/env. Peak Python traced memory across runs was modest (tens of KiB to a few MiB per run; max traced ~9 MB on Test J not Test A). Harness-reported process RSS field is macOS bytes, approximately 28.7 MiB peak for the Python process.
- Per-family completed / ≥95%: state machines 4/4, filesystems 1/1, databases 3/3, software systems 4/4, resource management 5/5, distributed workflows 1/2.

## What succeeded and where it stopped

Completed and exact (100% held-out) examples: `sm_toggle_counter` (6 states), `sm_hidden_after_three` (4), `sm_combo_lock` (4), `sm_polarity_drift` (6 static), `fs_v1_cap3` (7), `db_v1_basic` (6), `db_v2_no_trigger` (8), `db_v4_two_rows` (18), all four parameterized SWE variants (8–13 states), five parameterized resource variants (16–42 states, including hidden-mode 30 states), `dist_v3_delay3_hidden` (6 states, accuracy 0.9997; hidden cooldown underfit as shown by explicit cex later).

Aborted cases and causes:

- **17 budget aborts** (20,000-action/8 s cap saturated; runs abort within ~0.3–0.5 s of pure Python work):
  - unbounded state: `sm_unbounded_counter`, frozen `FSWorld`/`GitWorld`/`DistributedWorld` (sizes/commit counters/queue counters unbounded in observable output), `fs_v2_unbounded`, `fs_v4_two_files_unbounded`, `dist_v4_unbounded`;
  - larger finite/product state spaces or large alphabets: frozen `SQLiteWorld` (29 actions), frozen `InfraWorld` (13 actions), `fs_v3_two_files_cap4` (8 actions), `fs_v5_hidden_perms` (10 actions), `db_v3_txn` (10), `db_v5_txn_no_trigger` (12), `sw_frozen_swe` (4 actions but unbounded `runs` in frozen observation), `res_frozen_infra`, `res_v4_hidden_mode` was actually learned at 30 states in second run, `dist_frozen_dist`, `dist_v1_delay2`, `dist_v2_delay1` (80) and `dist_v5_worker_down`.
- **1 native nondeterminism rejection**: `sm_nondet_flaky` aborted with `NonDeterminismError` after 18 actions (deterministic L* cannot represent stochastic `send` output).
- Frozen REALITY-QUAL worlds: **0/6 completed** at the 20,000 action / 8 s limit because their full action interfaces and unbounded/full-state observations exceed the explicit-table learning budget. This is a scoped support failure, not a parsing failure.

## Limitations (Test A, B and C distinctions)

- **A — unknown structure with known alphabet**: supported for small finite deterministic systems; 19 usable models.
- **B — unknown semantics with known interaction interface**: supported under the same scope; transition behavior is learned, but interface/observation encoding was manually built.
- **C — actions and state representation not predefined**: **not supported natively**. The harness had to define the action alphabet, grounded parameters, observation projection and reset semantics manually; AALpy has no discovery of available actions or symbolic observation predicates. Approaches like compositional/partitioned learning are research extensions, not upstream features.

**Qualification status:** supported unfamiliar world construction **FAIL on full suite (19/36 = 53%; 17/22 finite-small ≤8-symbol scope = 77% < 80%)**; **PASS within the narrow scope of declared finite deterministic small-alphabet environments** (all returned models ≥95%, most 100%). Unbounded, nondeterministic, large-alphabet and frozen full-interface environments are **unsupported** within the tested budgets.
