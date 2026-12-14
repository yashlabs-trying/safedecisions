# SCHEMA RL Readiness

**Question:** Could Schema-generated world models safely produce training experiences?  
**Answer:** **NO GO** for RL generation/training in current form. There is no RL adapter, reward channel, admission/quarantine, or independently validated outcome pipeline. Native Schema is an interactive game-playing harness; our bridge additionally measured learned-model reliability and found high held-out error at tight budgets. No neural training was performed.

---

## 1. Capability check

| Requirement for RL environment generation | Upstream Schema status | Evidence |
|---|---|---|
| Valid states | Generated model returns arbitrary Python output; harness validates grid shape/values only in ARC code path indirectly via comparisons; no state schema/invariants | `world.py:105–130, 483–568` |
| Action spaces | Environment supplies finite action IDs; model plan uses them; no general action-validity model beyond env legal list | `agent.py:566–581` |
| Transitions | Generated deterministic Python transition model (may be stateful); no reward/transition ground-truth admission | `world.py:66–175` |
| Reset behavior | ARC env has RESET action and per-level entry grids; generated model has `init_state(entry_grid)`; no general external reset semantics | `world.py:93–103`, `timestep.py`, `agent.py:548` |
| Rewards | **No reward channel in native Schema**; only level_up/dead/win flags and game score/environment state | `world.py:_score_step`, `events.py` |
| Terminal conditions | Native env provides game over/win; generated model may return flags `dead/win/level_up`; no general terminal validation against side effects | `agent.py:212–231`, `world.py:483–517` |
| Experience diversity | ARC has 25 games; native runs bounded; bridge suite has 36 synthetic instances/6 families, but no curriculum/difficulty generator in Schema | `results/environment_manifest.json` |
| Independent verification | Only env readback during live ARC; no admission/replay pipeline for exported trajectories; bridge offline evaluation is our extension | `agent.py:175–231`; `results/*` |
| Provenance | Strong: `events.jsonl`, git commits/tags, snapshots, notes, sessions, driver events | native traces and `agent.py:273–336` |
| Experience invalidation | **Absent** | no invalidation/quarantine/provenance DAG in upstream |
| Reward-hacking testing | **Not applicable / not implemented** (no reward); terminal/win flags can be gamed only through actual env win check | source audit |

Schema's genuine strength for RL-adjacent use is **provenance**: every native run has per-turn git commits, level snapshots, `events.jsonl`, model revisions, and raw CLI usage. That is worth adopting. It is not sufficient for RL.

---

## 2. Empirical experience quality from the bridge

We generated holdout trajectories from frozen bridge models and compared to independent ground truth:

| Corpus | Transitions | Exact state/reward? | Wrong emitted | Complete trajectories |
|---|---:|---|---:|---:|
| Bridge 36 primary (2 turns/12 actions), held-out 100-step | 3,600 | Only 2 patterns complete; 2,746 wrong | 76.3% | 2/36 through 10k |
| Bridge extended 7 (4 turns/32 actions), held-out 100-step | 700 | 4/7 complete through 10k; 196 wrong | 28.0% | 4/7 |
| Native ARC runs | 100 executed actions | Live env readback; 30 mispredictions detected | 30% executed mispredictions (4+8+18) | 0 full games won |
| Counterexample-repaired model (filesystem-0) | 100-step held-out | 13/13 history fit but held-out 5% | ~95% wrong | 0/1 |
| Drift-repaired 4 models | 100-step held-out | all history fit 100% but heldout 2–8% | ~92–98% wrong | 0/4 |

- **Incorrect transitions:** massive in the tight primary arm (76.3% of emitted predictions wrong); even after 32 actions, 3/7 selected instances were wrong. A training corpus built from models that passed backtest alone would be heavily contaminated.
- **Incorrect rewards:** not measurable because Schema/bridge environments have no reward function. Native ARC only provides win/level flags; no reward-expression induction exists.
- **Incorrect terminal states:** not measured; native `is_win_condition` is backtest-coherence checked, not held-out checked; bridge has no win flags.
- **Duplicate experiences:** not measured in Schema native; no trajectory export/admission; bridge held-out sequences are random and not deduplicated.
- **Throughput:** native ARC 100 actions in 710 s model-turn wall with 21.6M cumulative input tokens; bridge 432 actions in ~864 s with 609k input tokens; low throughput relative to the costs.
- **Admission:** none. No mechanism detects contaminated experience before it enters training. Our only detection is external ground-truth comparison in the evaluation harness.

---

## 3. Reward hacking and terminal-condition exploitation

Because Schema has no programmable reward channel, we could not construct a reward-hacking probe equivalent to SafeDecisions' test. In ARC, reward is not an objective given to the model; the environment's level/win events are authoritative readback. The generated model's `is_win_condition`/flags can claim win/level_up, but native `_execute` checks actual environment flags and stops on mismatch (`agent.py:211–231`), so false completion is detected after execution (and the first wrong action is still physically executed).

For a generic RL extension, the bridge's false-completion risk is demonstrated indirectly: models passed backtest / history fit while predicting the wrong state on held-out actions; if their predicted `done`/reward were used as experience labels, they would be wrong. No admission layer exists to reject them.

---

## 4. What would be required before RL

1. Add an explicit reward/terminal reader from the environment (not generated model claims) and independently validate rewards/terminals.
2. Build an experience admission gate: replay a stratified sample and all reward/terminal claims against real env; reject/quarantine mismatches; provenance DAG with invalidation propagation.
3. Add held-out validation (not just recorded-history backtest) before freezing a model for experience generation; require calibrated coverage/UNKNOWN.
4. Record reset/terminal diversity; the 36-world bridge had no reward channel and only one family's models reached complete held-out fidelity at the extended budget.
5. Fix untrusted-code execution/credential isolation before running adjacency at scale.
6. Only then run a bounded RL environment evaluation; no model-weight training in this phase.

---

## 5. Verdict

**RL readiness: NO GO.**
Schema's generated world models can be **executable and predictive** on some environments, but the repository lacks RL semantics (rewards, admission, reset/terminal qualification, invalidation) and its learned models at realistic budgets have high held-out error. Native Schema's per-step mismatch check is a useful containment behavior but not a substitute for an RL experience qualification layer.
