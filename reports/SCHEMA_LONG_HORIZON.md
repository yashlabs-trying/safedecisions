# SCHEMA Long-Horizon Fidelity

**Scope:** Frozen generated models evaluated offline against independent truth in the six-family bridge worlds; native ARC step behavior from traces. No intermediate observations are given in open-loop evaluation.  
**Raw:** `research/schema-eval/results/bridge_episodes.jsonl`, `bridge_extended.jsonl`, `budget_curve.jsonl`, `results/summary.json`, native traces under `traces/upstream_arc_*`.

---

## 1. What was actually measured

### Bridge (experimental, not native Schema)
After the interaction/learning phase, each generated `world_model.py` was **frozen** and executed on a fresh held-out random action sequence from the same environment's initial state (seed `case.seed+9999`), horizon 10,000 for the 36-environment primary run and 7-environment extended run; horizon 1,000 for the budget-curve and model-comparison runs. Every predicted observation vector was compared with independently executed ground truth at every step. No intermediate observations, no correction, no LLM calls during this rollout.

Important distinction: **the 36-environment primary models were not constructed by upstream native Schema**; they were constructed by our Schema-style bridge because upstream has only a grid-game interface. See `SCHEMA_UNFAMILIAR_WORLDS.md`.

### Native Schema (ARC)
Native Schema always executes actions in the live local ARC game, checking each committed action prediction after execution (`_execute`/`_model_step_ok`). We did **not** freeze native final ARC models and run them open-loop for 10,000 actions; that would have required a separate replay harness and independent evaluator not built within budget. Therefore native long-horizon numbers below are **executed-action mismatch counts from bounded runs**, not 10k frozen-model fidelity. This gap is explicit.

---

## 2. Primary 36-environment frozen-model results (2 turns / 12 actions)

| Horizon | Exact complete trajectories (dev 18 / sealed 18) | All exact complete | Mean prefix accuracy | Notes |
|---:|---:|---:|---:|---|
| 1 | 17 / 16 | 33/36 (91.7%) | 91.7% | almost every model predicts the first held-out action |
| 10 | 2 / 1 | 3/36 (8.3%) | 39.7% | most fail before 10 steps |
| 100 | 2 / 0 | 2/36 (5.6%) | 9.0% | only two dev models |
| 1,000 | 2 / 0 | 2/36 (5.6%) | 5.9% | no new failures after 100 for those two |
| 10,000 | 2 / 0 | 2/36 (5.6%) | 5.6% | same two complete; no hidden accumulation error observed |

- **Single-step accuracy** on held-out sequences: 33/36 exact first step, but only 2/36 fully reliable.
- **Complete trajectory correctness:** 2/36 at 100 and 10,000 steps (both `distributed_workflows-0` and `distributed_workflows-2`, dev; one reached 10,000 output in 2/36; both completed exact).
- **First material error horizon:** 34/36 had at least one error; min 1, median **4**, max 13. The two complete models are right-censored at 10,000 (no error observed).
- **State divergence:** first divergence usually at a hidden-state/precondition branch (see failure examples). For 34 failures, after first divergence no correction; remainder wrong.
- **Accumulated reward error:** **NOT MEASURED** — the generic environments define observations, not a reward signal; no reward field was supplied.
- **Delayed-effect accuracy:** not aggregated separately; observed failures include hidden cooldown/trigger/mode. In the expanded 32-action runs, two failures first erred at steps 20 and 32 on delayed/conditional effects.
- **Incorrect goal completion / policy-driven condition:** **NOT TESTED** for bridge; the bridge has no goal/reward planner. Native ARC reports win/level flags but no policy-driven long-horizon 10k test.
- **Real-world interventions / model revisions during 10k:** 0 by design (frozen open-loop). Real model calls during learning: 72 for 36 primary; 28 for 7 extended.
- **Completed vs abandoned:** primary 2/36 completed (5.6%), 34/36 failed; no trajectory was reclassified as successful when truncated.

---

## 3. Larger-budget bridge subset (4 turns / 32 actions, 7 instances)

| Horizon | Exact complete | Mean prefix accuracy |
|---:|---:|---:|
| 1 | 6/7 | 85.7% |
| 10 | 6/7 | 85.7% |
| 100 | 4/7 | 64.3% |
| 1,000 | 4/7 | 57.9% |
| 10,000 | **4/7 (57.1%)** | 57.2% |

- **Complete 10,000-step fidelity:** 4/7 on this selected subset (4/4 dev, 0/3 sealed). Each of the 4 exact models matched all 10,000 predicted observations against truth (no state divergence or reward/flag comparison; no reward in these envs).
- **First-error horizons for failures:** 1, 20, 32. The `software_systems-3` failure is the most informative: it passed 32/32 backtest yet failed held-out at step 1.
- **Budget dependency:** at primary 2 turns/12 actions only 5.6% completed 10k; at 4 turns/32 actions 57.1% completed on the selected dev-heavy subset. This is not evidence of robustness; sealed instances remained 0/3.

---

## 4. Budget curve long-horizon (6 dev, 1,000-step held-out)

| Budget | Held-out complete at 100 | Held-out complete at 1,000 | Mean 100-step prefix accuracy |
|---:|---:|---:|---:|
| 0 | 0/6 | 0/6 | 0.3% |
| 5 | 0/6 | 0/6 | 2.5% |
| 20 (actual 16 actions) | 1/6 | 1/6 | 19.3% |
| 12 (subset primary) | 0/6 | 0/6 | 3.3% |
| 32 (extended 7, horizon 10k) | 4/7 | 4/7 | 64.3% |

At 0–20 actions, even when backtest was perfect, held-out trajectories failed within a few steps. At 32 actions, one dev subset generalized through 10k; sealed counterparts did not.

---

## 5. Native ARC executed-action behavior

Native traces (`events.jsonl`/`usage_events.jsonl`) show step-level behavior over 30–40 actions, not open-loop 10k:

| Game | Executed actions | Mispredictions detected after action | First level-up action | Levels cleared | Full game? |
|---|---:|---:|---:|---:|---|
| ls20 | 30 | 4 | 13 | 1/7 | No |
| vc33 | 30 | 8 | 7 | 2/7 | No |
| sc25 | 40 | 18 | 20 | 2/6 | No |

`_execute` checks each action's model prediction after the environment step; on mismatch it stops the remaining plan. This is **strong step-level error containment** (no long wrong plan continues blindly) but not long-horizon open-loop fidelity, and it pays one physically executed wrong action per first mismatch. Every mispredicted executed step was detected (`model_mispredicted` event); however, final recorded backtests were not all zero-mismatch (ls20 15/16; vc33 25/25; sc25 32/32), and held-out generalization was not tested.

---

## 6. Comparison to SafeDecisions omitted-mechanism stress test

SafeDecisions REALITY-QUAL long-horizon result (`research/schema-eval/results/safedecisions_reality_qual_reference.json`, historical):

- Exact declared models: 18/18 complete through 10,000 steps (180,000/180,000 exact).
- One omitted mechanism: 0/18 complete; first error median **3** (range 2–31); 60,073/60,162 accepted predictions wrong (99.85%); no disclosure/correction.

Matched concept (not identical environments): bridge Schema-style models at **32 actions / 4 calls** on 4 dev cases achieved 4/4 exact 10,000-step fidelity; at **12 actions / 2 calls** on 36 cases they achieved 2/36 exact and first-error median 4. The key difference is not that Schema's executor is more accurate (both are exact when their model matches the environment), but that Schema's loop can **discover a wrong model through action mismatches and revise it**. It does not eliminate the issue: low-budget bridge models were often wrong (76.3% of held-out predictions wrong), and repair after counterexamples often overfit (see `SCHEMA_TRANSFER_AND_DRIFT.md`).

---

## 7. Verdict

- **Exact declared-model long-horizon fidelity:** no intrinsic accumulation defect observed in 10k frozen bridge rollouts for the 4 extended successful models; this is consistent with SafeDecisions' exact-model finding (executors are deterministic).
- **Learned-model long-horizon fidelity:** **PARTIAL / FAIL at realistic tight budgets** (2/36 complete at 12 actions; 0/18 sealed); **PARTIAL** at larger selected budget (4/7 dev-selected, 0/3 sealed).
- **Native Schema 10k open-loop fidelity:** **NOT TESTED**. Only bounded live-game executed-action traces exist.
- **Closed-loop long-horizon:** not run as a full 10k correction experiment; native does per-action verification and reactive correction; bridge drift/repair shows detection works but one-shot repair generalizes poorly (post-repair 100-step accuracy 2–8% in 4/4 cases). See `SCHEMA_TRANSFER_AND_DRIFT.md`.
