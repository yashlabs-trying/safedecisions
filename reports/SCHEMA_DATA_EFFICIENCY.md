# SCHEMA Data Efficiency and Probing

**Scope:** Experimental Schema-style bridge, because native Schema's interface is ARC-specific and has no observation-budget parameter. Upstream native runs used whole public ARC games; we did not run a native budget curve.  
**Raw:** `research/schema-eval/results/budget_curve.jsonl`, `bridge_episodes.jsonl`, `bridge_extended.jsonl`.

---

## 1. Budget experiment actually run

Six development instances (one per family): `unknown_state_machine-0`, `filesystem-1`, `databases-0`, `software_systems-0`, `resource_management-1`, `distributed_workflows-1`. Same frozen instances and seeds. Two model turns; action budgets **0, 5, 20** (0 uses one turn; 20 is capped at 16 by the bridge's 8-actions-per-turn limit). Separately, the full 36-environment primary run used **12 actions / 2 turns**, and 7 selected instances used **32 actions / 4 turns**.

This is **not** the full nested `0 → 1 → 5 → 10 → 20 → 50 → 100` curve requested. We report the exact budgets attempted (0, 5, 12, 20, 32) and mark 1, 10, 50, 100 as **NOT TESTED** to avoid inventing results.

---

## 2. Observation budget curve (6 dev instances, held-out 100-step action sequence)

| Budget (actions) | Model calls | Actions used (actual) | Backtest 100% runs | Held-out 1-step complete | Held-out 10-step complete | Held-out 100-step complete | Mean held-out 100 accuracy | First-error median |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 6 | 0 | 0/6 (no history) | 1/6 | 0/6 | 0/6 | 0.3% | 1 |
| 5 | 6 | 5 | 6/6 | 5/6 | 0/6 | 0/6 | 2.5% | 2.5 |
| 20 | 6 | 16 | 1/6 | 6/6 | 1/6 | 1/6 | 19.3% | 4 |
| 12 (primary 36-env set, subset of these 6) | 12 | 12 | 0/6 | 6/6 | 0/6 | 0/6 | 3.3% | 4.5 |
| 32 (4 turns, 7-env extended set) | 28 | 32 | 5/7 | 6/7 | 6/7 | 4/7 | 64.3% | 20 (n=3) |

Note: budget 20 maxes at 16 because the bridge caps each model turn at 8 actions; the full 36-run at budget 12 used 12. Budget 32 extends to 4 turns, so it changes both actions and model calls; this is a protocol difference, not a pure action-budget curve. The 6-instance rows at 0/5/20 are paired by instance; the 32 row uses 7 instances: four of these six (`databases-0`, `filesystem-1`, `resource_management-1`, `distributed_workflows-1`) plus three sealed instances (`databases-3`, `software_systems-3`, `unknown_state_machine-3`).

**Minimum evidence observed:**
- **0–5 actions:** no model reached 90% held-out 100-step accuracy; all 6 budget-5 models passed their own 5/5 backtests yet scored 0–5% held-out.
- **20 actions/2 calls:** 1/6 (software_systems-0) reached 100% held-out; others remained 0–5%.
- **32 actions/4 calls (7 selected):** 4/7 reached 100% held-out and completed 10,000 steps; 3/7 failed (0–31% held-out 100).
- Therefore the threshold evidence is: **>20 actions and >2 model turns** is needed for the harder variants; 32 actions solved 4 dev variants but 0/3 sealed variants under the same budget. We cannot certify 90/95/99% threshold budgets from these data; the observed transition is sharp and small-sample.

**Coverage:** emitted prediction coverage was 100% in the bridge (the model always emitted an observation vector); acceptance coverage (if admitting only externally verified predictions) would drop to only the complete runs. Backtest acceptance was much higher and misleading: at budget 5, 6/6 passed 5/5 backtest while 0/6 passed held-out 100.

---

## 3. Probing strategy comparison

| Strategy | Implemented upstream? | Tested here? | Result |
|---|---|---|---|
| Active hypothesis-driven probing | Yes, via LLM choosing actions using history/mismatch/notes; no explicit information-gain objective | Yes (bridge) | With 2–4 turns it can learn some mechanisms; no measurement that its actions are information-optimal |
| Random exploration | No | No | NOT TESTED |
| Sequential exploration | No | No | NOT TESTED |
| Simple information-gain explorer | No | No | NOT TESTED |
| SafeDecisions Phase-15 discovery | Separate system | Not run on identical envs | Real activation family: 79.2% no-probe → 100% at 10 probes across 24 fixtures; no generic observations/actions |

We did **not** fabricate a random/sequential baseline. The honest statement is that native and bridge Schema use LLM-chosen probes and we did not obtain a matched random/information-gain comparison. Repeated or redundant calls are visible in the budget data: at budget 12 the 36 runs spent 609,336 input tokens and 10,922 output tokens for 432 actions (72 calls); at budget 5, six runs spent 5 actions each but still needed 6 model calls. Each budget-0 model call still cost a full prompt (~8k input tokens) without any observation.

From traces, action choice often explores only a few branches: at budget 5 all six models fit 5/5 history, indicating they can memorize the small observed set, not that five observations suffice. The 32-action extended runs show extra turns/actions matter, but no explicit active-learning metric (expected information gain, coverage of state-action pairs) was logged by Schema.

---

## 4. Cost per construction

| Protocol | Instances | Model calls | Actions | Input tokens | Cached | Output tokens | Wall (model turns) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Primary bridge 2 turns/12 actions | 36 | 72 | 432 | 609,336 | 497,664 | 10,922 | ~864 s |
| Extended 4 turns/32 actions | 7 | 28 | 224 | 249,178 | 193,536 | 6,321 | ~319 s |
| Budget curve 0/5/20 | 18 | 30 | 126 | 252,097 | 207,360 | 3,662 | ~286 s |
| Native ARC 3 games | 3 | 41 turns | 100 | 21,641,047 | 20,485,632 | 99,058 | ~710 s |

Tokens per discovered rule cannot be isolated because Schema does not report discrete "rules discovered"; code is synthesized as a whole program. Tokens per verified environment at the primary budget: 609,336 / 36 ≈ 16,926 input tokens/env, of which only 2 environments verified completely. At the extended budget: 249,178 / 7 ≈ 35,597 input tokens/env, 4/7 verified. Native ARC: 21.6M input tokens for 3 partial games (1–2 levels each), with cumulative context growth dominating cost.

---

## 5. Answer to the central minimum-data question

For the bridge on these environments:

- **0 observations:** no useful held-out accuracy (0–2%).
- **5 observations:** models achieve perfect *history* backtest but only 0–6% held-out accuracy; no 90/95/99% threshold met.
- **20 observations (2 turns):** 1/6 reaches 100% held-out; not a reliable threshold.
- **32 observations (4 turns, selected dev):** 4/7 reach 100% held-out through 10,000 steps; sealed instances fail at the same budget.

**Minimum observations for 90%, 95%, 99% accepted accuracy at meaningful coverage: NOT ESTABLISHED.** The data show a steep dependence on both action count and number of model-retry turns, with high variance across hidden mechanisms and sealed variants. A proper nested-budget experiment with multiple model seeds and larger n is required; our 235-minute budget and model-call cost limited the tested grid.

## 6. Verdict

**Data efficiency: FAIL / INSUFFICIENT EVIDENCE for the stated targets.** Native Schema has no measurement of this kind; bridge evidence shows data-efficient induction is possible on some mechanisms after ~32 actions but not reliable, and backtest acceptance is a poor proxy for held-out validity.
