# Test A — Automatic Unfamiliar World Construction

## Frozen 120-environment suite

- Instances: 120 across six independent executable families (40 development, 40 sealed, 40 held-out).
- Construction success: **118/120 (98.3%)**, Wilson 95% 94.1–99.5%.
- Exact transition accuracy on held-out valid schedules: **100.00%**.
- Accuracy on held-out random schedules including rejected actions: **99.98%**.
- Native Graph IR compile + run: **120/120** complete; all learned models compiled through unchanged Rust core.
- Manual domain transition rules: **0**. Interface supplied raw observation vectors, action labels, and reward/terminated/invariant observations only.
- Cost: median 399.5 actions, 900.0 counted interactions, 3.68s per instance.

### By split

| Split | Instances | Success | Success % |
|---|---:|---:|---:|
| development | 40 | 40 | 100.0% |
| sealed | 40 | 40 | 100.0% |
| held_out | 40 | 38 | 95.0% |

### By family

- **distributed_workflow**: 18/20 success; held-out valid accuracy 100.0%; random-action accuracy 99.90%; median actions 385.0, interactions 915.5, wall 3.85s; native OK 20/20
- **filesystem**: 20/20 success; held-out valid accuracy 100.0%; random-action accuracy 100.00%; median actions 372.0, interactions 843.5, wall 5.45s; native OK 20/20
- **git_repository**: 20/20 success; held-out valid accuracy 100.0%; random-action accuracy 100.00%; median actions 414.0, interactions 893.5, wall 2.52s; native OK 20/20
- **infrastructure**: 20/20 success; held-out valid accuracy 100.0%; random-action accuracy 100.00%; median actions 457.0, interactions 994.0, wall 3.50s; native OK 20/20
- **software_python**: 20/20 success; held-out valid accuracy 100.0%; random-action accuracy 100.00%; median actions 382.0, interactions 866.0, wall 0.89s; native OK 20/20
- **sqlite_database**: 20/20 success; held-out valid accuracy 100.0%; random-action accuracy 100.00%; median actions 460.0, interactions 1020.0, wall 32.00s; native OK 20/20

### Failures

2 of 120 cases failed the full success criterion (valid held-out schedule and random-action schedule both exact):
- `rq-100` (distributed_workflow, held_out) — valid held-out exact=True, random failure at step 21 action `process` tags=['state', 'reward']
- `rq-117` (distributed_workflow, held_out) — valid held-out exact=True, random failure at step 27 action `process` tags=['state', 'reward']

## Unfamiliar-semantics probes (within supported rule families)

- 11/12 (91.7%) exact on held-out random schedules (150 steps each).
- Scope: activation mechanisms always/toggle/needs_resource/needs_dependency/delayed/threshold/conditional with varied resource limits, delays, thresholds and dependency settings.
- Construction cost: 230–300 actions, 492–? interactions; all compiled without manual semantic rules.
- One probe (`toggle_r7`) achieved 98.67% step accuracy rather than complete exactness.

## Unsupported representations

- 4/4 returned **UNKNOWN** (string-valued observations; hidden-state parity where same observation/action has contradictory outcomes). No fabricated model was accepted.

## Discovery modes

| Mode | Instances | Success | Success % | Median actions |
|---|---:|---:|---:|---:|
| black-box (primary) | 120 | 118 | 98.3% | 399.5 |
| grey-box subset | 12 | 11 | 91.7% | 322.0 |
| white-box subset | 12 | 11 | 91.7% | 322.0 |

Grey/white modes were not needed to reach the same construction success on the subset; metadata inspection was counted.
