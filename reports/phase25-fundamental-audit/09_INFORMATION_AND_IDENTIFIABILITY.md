# Information and Identifiability Audit
## Constructive collision/suffix experiment (`phase25_audit/audit_identifiability.py`)
Method: BFS all action histories up to depth6 from initial state, find two histories reaching identical observed prefix but different full internal state (same-observation collision), then BFS action suffixes up to length5 to find first divergence in acceptance/observed state. Bound is constructive; no collision found = bounded negative only, not proof of unidentifiability. Results for14 selected hidden envs:
| Environment | Hidden dim | Collision found | Shortest distinguishing suffix | Total observations from collision pair+suffix (upper bound) |
|---|---:|---:|---:|---:|
| p24_hidden_counter_bonus_v0_dev | 1 | True | 3 | 6 |
| p24_hidden_delayed_pulse_v0_dev | 2 | True | 2 | 3 |
| p24_hidden_counter_gate_v0_dev | 1 | True | 2 | 3 |
| p24_hidden_mod_v0_dev | 1 | True | 1 | 2 |
| p24_hidden_flag_counter_v0_dev | 2 | True | 3 | 4 |
| p24_hidden_two_indep_v0_dev | 2 | True | 4 | 5 |
| p24_hidden_coupled_counters_v0_dev | 2 | True | 1 | 2 |
| p24_hidden_permissions_v0_dev | 2 | True | 1 | 2 |
| p24_hidden_fsm_v0_dev | 1 | True | 1 | 2 |
| p24_hidden_queue_retry_v0_dev | 3 | True | 1 | 2 |
| p24_hidden_state_alias_v0_dev | 2 | True | 3 | 4 |
| p24_hidden_misleading_offset_v0_dev | 1 | True | 3 | 4 |
| p24_hidden_rare_threshold_v0_dev | 1 | True | 4 | 5 |
| p24_hidden_counter_gate_v3_holdout | 1 | True | 4 | 5 |

- **All14** hidden envs have an observable collision and a distinguishing suffix of **1–4 actions**; total history+suffix observations needed is **2–6**, whereas normal learner budgets are100 (fresh/historical) and staged up to1000. Therefore for these mechanics, the failure to discover/validate is **not lack of observation quantity or fundamental identifiability**; it is insufficient observation diversity/experiment selection (collision histories often not tried), representation/search (correct latent family not attempted), and validation/candidate selection (wrong proxies accepted). We do not claim all ambiguous envs are identifiable; stochastic/irregular and outside-grammar environments are separately marked not identifiable deterministic or unsupported.
- **Budget inference:** with evidence requirement≤6 observations for these mechanisms, budget5 is near floor,10–25 theoretically sufficient for suffix coverage if experiments select suffixes from collisions; our earlier observation-efficiency staged results show budget25 starts solving math controls inB/D but hidden discovery remains poor—experiment selector does not target collision histories/suffixes systematically. For mechanisms with multiple hidden vars (2–3), suffix length remains≤4 in sample; no collision found only for none of14 within depth6, so no evidence of fundamental unidentifiability in this set.
- **Distinguishing action sequences available:** stored in `raw/identifiability_audit.json` (`collision_histories`, `distinguishing_example`); these can be used by a future active experiment planner. Current selector (`experiments24.select_sequence24`) optimizes predicted-outcome disagreement of current candidate pool, not observation-equivalence collision separation; when correct candidate absent/inconsistent, selected sequences mostly distinguish wrong proxies and fail to target true latent difference.
- **Information-theoretic limits:** finite deterministic envs with observed collisions can in principle identify equivalence classes only up to behavioral equivalence; hidden structure may be non-unique (queue solved by counter proxy on 80 steps; permissions proxy; dual wrong agreement). Stochastic envs cannot yield deterministic exact models; correct treatment is calibrated UNKNOWN/probability (currently absent; abstention only).
