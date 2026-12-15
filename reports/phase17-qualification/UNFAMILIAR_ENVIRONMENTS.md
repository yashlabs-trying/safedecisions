# Unfamiliar Environment Discovery on Sealed Benchmark V2

## Full black-box run, budget 250 actions, discovery timeout 20s

- Environments: **120** (20 familiar mechanisms/unfamiliar structure, 20 unfamiliar compositions, 30 previously unseen mechanisms, 20 hidden/latent, 15 dynamic changes, 15 real executable software).
- Construction success (model non-UNKNOWN, no unresolved, exact complete on both independent 80-step resynchronized trajectories): **56/120 (46.7%)**, Wilson 95% 38.0–55.6%.
- Graph IR compile success: **102/120 (85.0%)** — **46** extra models compiled while failing fidelity; timeouts 3/120.
- Raw resynchronized transition accuracy: **83.19%**; strict open-loop all-120 80-step completion: **57/120 (47.5%)**, mean transition accuracy 73.91%.
- Qualified strict open-loop acceptance: 6880/7769 = **88.56%** at **80.93%** coverage; silent error 11.44%.

### By category

| Category (n) | Resync success | Compile | Open-loop complete 80 | Open-loop raw acc | Qualified acc @ coverage |
|---|---:|---:|---:|---:|---:|
| dynamic_change (15) | 10/15 (66.7%) | 10/15 | 7/15 (46.7%) | 66.0% | 98.6% @ 76.0% |
| familiar_structure (20) | 11/20 (55.0%) | 19/20 | 13/20 (65.0%) | 84.5% | 88.1% @ 93.2% |
| hidden_latent (20) | 0/20 (0.0%) | 20/20 | 2/20 (10.0%) | 83.2% | 83.2% @ 100.0% |
| real_software (15) | 8/15 (53.3%) | 13/15 | 8/15 (53.3%) | 68.6% | 76.8% @ 80.4% |
| unfamiliar_composition (20) | 12/20 (60.0%) | 16/20 | 13/20 (65.0%) | 70.4% | 88.0% @ 80.0% |
| unseen_mechanisms (30) | 15/30 (50.0%) | 24/30 | 14/30 (46.7%) | 69.6% | 96.6% @ 63.3% |

### Representative kind boundaries

- **Succeeded:** dep_chain 5/5, cascade_gate 4/4, resource_gate 5/5, reversible_lock 5/5, trigger_rebind 5/5, version_threshold 5/5, two_stage_workflow 4/4, delayed_visible 4/5, sqlite_trigger 3/3, filesystem_real 3/3, sqlite_workflow 2/2.
- **Failed systematically:** hidden_gate 0/4, hidden_resource 0/4, hidden_counter_effect 0/4, hidden_mode 0/4, hidden_delay 0/4 (hidden category 0/20); mod_advance 0/5; square_nonlinear 2/5; coupled_counters 0/4 (one timeout); entity_permissions 0/5; sqlite_unique 0/5; git_real 0/2 (timeout); stochastic_coin 0/5 (UNKNOWN); step_change_hidden 0/5 (UNKNOWN); threshold_alarm 1/4; counter_ops 1/5.

## Discovery modes (black/grey/white)

Stratified 12 envs ×3 modes budget 180: identical results: black-box = grey-box = white-box: success 2/12 (16.7%), mean actions 146.3, mean 80-step accuracy 73.75%. **Phase 17 discovery never inspects white/grey metadata/source**, so these modes offer no additional capability and are not evidence of white-box utilization.

## Answer

The system automatically discovers some genuinely unfamiliar compact visible mechanisms (composition/order/shared-resource visible, resource gates, triggers, delayed visible), but fails on hidden state, nonlinear modular arithmetic, complex multi-entity constraint semantics, and real SQLite UNIQUE / git. Overall 46.7% construction and 47.5% strict open-loop 80-step completion do not meet release targets for broader unseen domains.
