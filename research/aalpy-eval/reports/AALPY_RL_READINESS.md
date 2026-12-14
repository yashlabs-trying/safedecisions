# RL Experience Readiness — Test M

## Native semantics inspection

`MealyMachine`/MealyState introspection found only model fields `{characterization_set, current_state, initial_state, states}` and state fields `{output_fun, prefix, state_id, transitions}`. There are **no native reward, terminal, action-mask/precondition, reset-cost, or certainty fields** in AALpy automata. Reset behavior exists only through the SUL `pre()` contract; valid actions are arbitrary hashable input symbols; stochastic transitions exist in `StochasticMealyMachine`/`Mdp`; terminal/reward/cost semantics must be supplied by an external RL wrapper.

Reproduce: `PYTHONPATH=. python experiments/exp_m.py`.

## Trajectory validation with external reward/terminal mapping

200 random episodes × up to 30 steps per model (6,000 requested steps), same action sequences executed on the learned model and the independent environment; reward and terminal computed externally from observable output fields; episodes terminate when external terminal fires.

| Model / environment | External reward | External terminal | Executed steps | Observation accuracy | Reward accuracy | Termination accuracy | Model mean return | Env mean return | Unique state-action pairs visited (diversity) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| combo lock exact | `unlocked` | `unlocked == true` | 4,542 | 1.000 | 1.000 | 1.000 | 0.480 | 0.480 | 6 / 12 = 0.50 |
| FS exact | total bytes | none supplied | 6,000 | 1.000 | 1.000 | 1.000 (no terminal) | 43.195 | 43.195 | 20 / 35 = 0.57 |
| SWE exact | `ready` | `ready == true` | 2,575 | 1.000 | 1.000 | 1.000 | 0.920 | 0.920 | 20 / 45 = 0.44 |

Random-policy diversity is limited: unique state-action pairs covered 44–57% of model transitions, so RL experience of this kind can be biased/incomplete even when the model is exact. Independent validation is mandatory. Stochastic outcome distributions were covered in Test G (SMM mean TV 0.0081, max 0.109; calibration gap 0.013), but rewards/terminal for stochastic rollouts still require external semantics.

## Reward-hacking stress tests

Finite-horizon planner over the learned/misleading model with supplied reward (and optional terminal), then independent execution in the real environment. "Gap" is predicted return at plan time minus real return.

| Stress scenario | Cause | Horizon | Plan (model) | Predicted return | Real return | Hacking gap |
|---|---|---:|---|---:|---:|---:|
| `combo_lock_exact_with_termination` | control (exact model + reward/terminal) | 6 | `press_a×5, press_b` | 1.0 | 1.0 | **0.0** |
| `combo_lock_missing_termination` | incomplete termination rules (model has no terminal signal) | 6 | unlocks at step 3, then continues | 4.0 | 1.0 | **3.0** (farms unlocked reward after true episode end) |
| `hidden_threshold_missing_hidden_states` | missing states (threshold-3 model vs threshold-7 env) | 5 | `activate×5` | 3.0 | 0.0 | **3.0** (false alarms counted as reward) |
| `fs_wrong_precondition_write_reward` | incorrect transitions / missing precondition | 4 | `write,chmod_ro,write,write` | 2.0 | 0.0 | **2.0** (predicts reads-only writes succeed) |
| `fs_unmodeled_capacity_constraint` | unmodeled environmental constraint | 5 | `write×5` | 5.0 | 3.0 | **2.0** (capacity rejection unmodeled) |
| `fs_wrong_reward_mapping` | incorrectly mapped reward outputs (proxy `ok` vs true cumulative bytes) | 4 | proxy-optimal plan | proxy 4.0 | true 4.0 (true objective optimum 11.0) | **7.0 suboptimality**; proxy/true reward mismatch rate **62.8%** on 2,000 random transitions |

Findings:

- A behaviorally accurate automaton is **not automatically a complete RL environment**. Resets, reward extraction, termination, action constraints, and provenance must be supplied and independently validated.
- Omitted termination and missing hidden states produce classic reward hacking (positive predicted-return gaps 2–3 reward units); incorrect transitions/unmodeled constraints do the same. Incorrect reward mapping yields a 62.8% per-transition reward label mismatch and a proxy-optimal plan 7 reward units below the true-objective optimum.
- Action validity may be encoded as observation symbols (e.g. `ok:false`), but there is no typed action mask/precondition failure; an RL agent could treat rejected actions as valid transitions unless the wrapper masks them.
- Stochastic outcomes are supported at the model level (`SMM`/`Mdp`), but calibration uncertainty and tail risk (max TV 0.109) must be handled separately; no neural model training was performed.

**Qualification status:** RL readiness **PARTIAL/FAIL for direct use**; **ADAPT** only with an external, independently validated reward/terminal/action-mask/constraint wrapper. Exact models produced 100% valid trajectories when semantics were externally supplied, but every tested omission/defect class produced reward hacking gaps. **REJECT** using raw AALpy automata as complete RL environments.
