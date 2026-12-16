# The 36 Missing Historical Environments
## Identification and per-environment matrix
The exact 36 environments are the hidden-scope Phase24 benchmark records classified unrepresentable by our Phase24 analyst mapping (39/75 represented; 36 missing), stored in `raw/missing36_ids.json` and full per-env matrix `raw/missing36_matrix.json`.

Composition of the 36:
- hidden_flag_counter 5 — guarded counter increment only while hidden flag true (library lacked guarded flag-counter updates).
- hidden_coupled_counters 5 — two coupled hidden counters with producer cap, consumer transfer and threshold output.
- hidden_fsm 5 — arbitrary hidden finite-state transition maps for two actions (outside template library; no general FSM induction).
- hidden_permissions 5 — guarded owner/admin boolean transitions and write guard.
- hidden_queue_retry 5 — queue capacity + pending delayed retry timer + reset (no queue/delay composition).
- hidden_two_indep 5 — two independent hidden counters with shared claim/reset.
- hidden_rare_threshold 4 — threshold caps 5/6/7/8 outside original cap2–4/5 range (one of these, K4 variant v0, was original representable).
- hidden_counter_gate 1 — cap5 variant outside original cap range.
- hidden_misleading_offset 1 — hidden initial counter value 3 outside enumerated initial range.

## Required summary (analyst mapping; full-architecture representation)
| Quantity | Count | Notes |
|---|---:|---|
| Original structurally representable hidden envs (Phase24) | 39/75 | From Phase24 analyst proxy |
| Missing/unrepresentable originally | 36/75 | Exact list in raw JSON |
| Additional representable through Spatial IR as supplied | **0/36** | Discrete hidden state/guards/FSM/queue not in ODE/polynomial observed-state language; numeric subcomponents only |
| Additional representable through hybrid composition/parameter extension | **26/36** | 5 flag, 5 two-indep, 5 coupled, 5 permissions via hybrid families; 5 caps/init extension; 1 extra counter_gate cap5? total 5+5+5+5+6=26; remaining10 queue5+fsm5 |
| Total representable hidden envs after integration | **65/75 (86.7%)** | Above 80% representation target |
| Automatically discovered with matching structural family ≥80 (E) | **7/36** (any behavioral ≥80 = 8/36) | Baseline A structural 2/36; E adds [counter_pair_coupled 4, counter_pair_independent 1]; 1 queue result is wrong proxy |
| Genuinely validated hidden models (strict1000) | **1/36** | Same as baseline cap5 counter gate; no strict improvement on missing set |
| Strict 80-step success (matching structure, E) | 7/36 (behavioral 8/36) | +5 structural / +6 behavioral over baseline |
| Strict 1000-step success | 1/36 | Coupled/two-indep 80-step successes fail by 1000 steps |

## Per-environment matrix summary (selected columns)
Full matrix rows include id, kind, level, split, params, initial, observe_n, Phase24 failure reason, Spatial IR supplied representability + note, hybrid representable/reason, and per-config A–I genuine80/strict1000/construction/accuracy/coverage/hallucination/hypothesis/spatial/timed_out. Representative rows:
| Env | Kind | Phase24 unrepresentable reason | Spatial supplied | Hybrid repr | A gen/strict | E gen/strict | E hypothesis family |
|---|---|---|---:|---:|---:|---:|---|
| p24_hidden_flag_counter_v0_dev | flag_counter | guarded flag-conditioned increment | no | yes | 0/0 | 0/0 | guarded_flag_counter (adopted, incomplete) |
| p24_hidden_two_indep_v0_dev | two_indep | two independent hidden counters | no | yes | 0/0 | 1/0 | counter_pair_independent |
| p24_hidden_coupled_counters_v0_dev | coupled | coupled two counters + threshold | no | yes | 0/0 | 1/0 | counter_pair_coupled |
| p24_hidden_coupled_counters_v2_dev | coupled | coupled two counters + threshold | no | yes | 0/0 | 1/0 | counter_pair_coupled |
| p24_hidden_coupled_counters_v3_holdout | coupled | coupled two counters | no | yes | 0/0 | 1/0 | counter_pair_coupled |
| p24_hidden_coupled_counters_v4_holdout | coupled | coupled two counters | no | yes | 0/0 | 1/0 | counter_pair_coupled |
| p24_hidden_queue_retry_v3_holdout | queue_retry | queue+retry timer | no | no | 0/0 | 1/0 (proxy) | counter_pair_coupled (wrong structure) |
| p24_hidden_permissions_v0_dev | permissions | guarded flag transitions | no | yes | 0/0 | 0/0 | counter_inc_reset proxy (wrong) |
| p24_hidden_fsm_v0_dev | FSM | arbitrary hidden transition map | no | no | 0/0 | 0/0 | none |
| p24_hidden_counter_gate_v3_holdout | counter cap5 | cap outside range | no | yes | 1/1 | 1/1 | counter_inc_reset (equivalent) |
| p24_hidden_rare_threshold_v1_dev | rare threshold | cap>4 outside range | no | yes | 1/0 | 1/0 | counter_inc_reset (behaviorally equivalent until 1000) |

## Answers to A–H per environment
For each of the 36, the raw matrix records:
A) Phase24 failure reason (guarded/coupled/FSM/queue/cap/initial as above).
B) Spatial IR as-supplied representability = no for all 36 full environments; numeric subcomponents only.
C) Combined representability = yes for 26 (hybrid families/extended parameters), no for queue5+FSM5.
D) Correct mathematical structure generated = structural-family match on 7/36 at ≥80 (behavioral 8/36); full per-env hypotheses stored in matrix/raw.
E) Parameters/initial conditions inferred exactly only for the strict successes/proper structures; most 80-step successes fail strict1000. The cap/initial extensions increase representability but automatic fitting succeeded only on cap5/K4-like variants; rare_threshold v1 model is a behavioral equivalent unbounded counter.
F) Limited real observations (budget 100) were used; budget was matched; no ground truth leaked to learner. Additional budget oracle later solved 3/6 sampled failures (permissions, flag_counter, two_indep).
G) Independent validation remains unsound: queue proxy and many incomplete models passed local validation; strict1000 catches most. No claim of validated recovery on the missing set beyond 1/36.
H) Strict 80-step: baseline A2→E8 behavioral (7 structural)/36; strict1000 baseline1→E1/36. Overall hidden75: behavioral ≥80 12→18 (16→24%), strict1000 7→4 due regressions on represented set. This directly answers the main scientific question: **hybrid representation expansion improves short-horizon discovery of previously missing mechanisms but does not yet improve long-horizon validated discovery; Spatial IR alone does not represent or discover these discrete hidden mechanisms.**
