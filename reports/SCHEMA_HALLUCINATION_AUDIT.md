# SCHEMA Hallucination and False-Confidence Audit

**Definitions used:**
- Raw hallucination rate = incorrect emitted predictions / all emitted predictions.
- Silent hallucination rate = incorrect accepted predictions / all accepted predictions.
- Acceptance coverage = accepted predictions / requested predictions.
- Detection recall = detected incorrect predictions / all incorrect predictions.

Schema has no explicit SAFE/UNSAFE/UNKNOWN label. Operationally, **acceptance** is: generated executable code emits a prediction and the harness either (a) commits/executes an action based on it (native), or (b) a frozen model emits it in our bridge offline evaluation. A native mismatch is detected after the action by `_model_step_ok`; a bridge offline mismatch is not detected (no verifier in that arm).  
**Raw data:** `results/hallucination_metrics.json`, `results/bridge_episodes.jsonl`, `results/bridge_extended.jsonl`, native `traces/upstream_arc_*/events.jsonl` and `usage_events.jsonl`.

---

## 1. Headline measurements

| Arm | Emitted / required | Wrong emitted | Raw hallucination | Silent hallucination | Coverage | Detection recall |
|---|---:|---:|---:|---:|---:|---:|
| Bridge 36, held-out 100-step (2 turns/12 actions) | 3,600 / 3,600 | 2,746 | **76.3%** | **76.3%** | 100% | **0%** (offline no verifier) |
| Bridge extended 7, held-out 100-step (4 turns/32 actions) | 700 / 700 | 196 | **28.0%** | **28.0%** | 100% | **0%** (offline no verifier) |
| Native ARC ls20 executed steps | 30 executed | 4 mispredictions | 13.3% of executed steps | 13.3% at first execution, then detected | 30/30 actions executed | **100%** of mismatches detected **after** action |
| Native ARC vc33 executed steps | 30 | 8 | 26.7% | 26.7% | 30/30 | 100% after action |
| Native ARC sc25 executed steps | 40 | 18 | 45.0% | 45.0% | 40/40 | 100% after action |

**Interpretation:** The native detection mechanism is real and valuable: every committed action is checked against the code's prediction, and the remainder of the plan is dropped on first mismatch (`agent.py:175–231`). But the first mismatched action is already executed; this is **reactive containment**, not pre-execution truth. The bridge's frozen models show the underlying semantic error rate: 76% wrong under a tight 12-action induction budget, 28% under 32 actions; offline no verifier was run, so all emitted predictions were silently accepted in that arm.

The bridge's held-out rate counts *all* 100 steps (not just until first error), whereas `SCHEMA_LONG_HORIZON.md` reports first-error prefix accuracy. This is why 76.3% wrong can coexist with 91.7% first-step complete: most models predict the first step correctly then diverge.

---

## 2. Backtest false confidence (zero-mismatch does not mean zero hallucination)

| Evidence | Backtest result | Held-out result |
|---|---:|---:|
| Primary `filesystem-0` | **12/12** fully correct | first error at step **2**; held-out 100 accuracy ~1% |
| Primary `databases-3` (sealed) | **12/12** fully correct | first error at step **1**; held-out 100 accuracy 0% |
| Budget-5 six dev instances | **6/6 passed 5/5** | held-out 100 accuracy 0–5% |
| Extended `software_systems-3` (sealed) | **32/32** fully correct | held-out 100 accuracy **0%** (first error step 1) |
| Extended sealed `databases-3` | 24/32 | held-out 100 19% |
| Counterexample-repaired `filesystem-0` | **13/13** fully correct | held-out 100 **5%** |
| Drift-repaired 4 models | **all backtest 100%** (33–40 steps) | held-out 100 **2–8%** |

Across the 36 primary runs, 4 models passed 100% backtest and **2 of those 4** failed held-out immediately. Across the budget curve, 7 models passed 100% backtest and **6 of 7** failed held-out. This is direct empirical demonstration of circular verification: the world model was checked only on transitions chosen/seen during interaction, and the model can encode a narrow action/observation pattern that fits those transitions but not the true mechanism.

Native traces show the same caution: final recorded backtests were 15/16 (ls20), 25/25 (vc33), 32/32 (sc25). A perfect native backtest on seen history would still not establish held-out generalization; our bridge quantifies how large that gap can be.

---

## 3. Hallucination taxonomy

| Category | Tested? | Evidence |
|---|---|---|
| Invented entities/state values | Yes (implicit in obs vectors) | Bridge predicted wrong observation values at first divergence (e.g., predicted `[0,0,0,1,2,1,2]` vs actual `[1,1,1,1,2,1,3]`); no entity names in raw vector. Native ARC models predicted grids/flags; mispredictions detected. |
| Incorrect initial state | Partly | Native entry grid supplied; model gets initial grid. Bridge initial obs supplied; models with zero history can be wrong immediately (0/6 budget-0 reach held-out 100 > 5%). |
| Fabricated action effects | Yes | `filesystem-0` predicted write to read-only file changes state; actual no-op. Sealed `software_systems-3` predicted unseen action effects. |
| Ignored actions | Yes | Models fit recorded no-ops but fail on random held-out action combos; first error often at an under-explored action. |
| Missing dependencies | Yes | `software_systems-3` ignored configuration/delay branch; `distributed_workflows-1` failed hidden cooldown at 12 actions before solving with 32; `databases` trigger variants. |
| Incorrect conditional effects | Yes | Hidden mode/trigger/cooldown/reserve conditions; bridge errors at steps 1–32. |
| Impossible states | In test observations no out-of-domain values (all integers), but predictions can be physically impossible (e.g., `done` before cooldown; write on read-only). |
| Incorrect delayed consequences | Yes | Hidden cooldown `distributed_workflows`; configuration latency `software_systems`; holdout failures; 32-action extended solved some. |
| Incorrect rewards | **NOT TESTED** | Bridge environments and native ARC have no numeric reward channel; only win/level flags exist in Schema. Cannot assess reward hallucination. |
| False task completion | Native only partial | Native runs never won a full game; `is_win_condition` coherence is backtest-checked (`_score_step`), but held-out win correctness not tested. Bridge no goal/reward channel. |
| Overconfident model acceptance | Yes | `filesystem-0`/`databases-3`/`software_systems-3` backtest 100% while held-out wrong; no UNKNOWN/confidence signal. |
| Undetected environmental changes | Yes | Bridge action-label swap: 4/4 detected after 1–8 actions by prediction mismatch; one-shot repair overfit (held-out 2–8%). Native not tested for drift. |
| Prompt/tool-result hallucination | Not directly measured | Native tool outputs were genuine (`tool_errors=0`); model reasoning is contained in text deltas, not evaluated for factual accuracy. |

---

## 4. False alarms, abstention, recovery latency, propagation

- **Native false-alarm behavior:** `_model_step_ok` returns false if any grid/flag mismatches; no probabilistic threshold, so no statistical false-alarm rate. Our 3 native runs had 100 tool errors = 0; no evidence of spurious mismatch flags beyond genuine differences. `ModelMispredicted` counts (4/30, 8/30, 18/40) were confirmed against action/current observations only via event logs; independent recheck of each grid not done here.
- **Native abstention/stop:** On mismatch the remainder of the committed plan is dropped; no UNKNOWN verdict. If the model is absent (`world is None`), `_execute` stops after one action ("no world model to self-check yet"). If backtest says all correct, no abstention.
- **Recovery latency (native):** mismatch detection occurs on the same action (before next turn); next turn starts after the coding CLI round-trip (wall per turn from 12–20 s at low reasoning). Number of incorrect executed actions per detected episode = 1 (the mismatching step). Remaining plan actions are not executed.
- **Downstream contamination:** native drops remainder of plan on first mismatch, limiting intra-plan contamination; the wrong action's physical effect remains (no rollback). Bridge drift test showed 0 wrong actions before first mismatch, 1 wrong action executed at detection, then containment; however after one-shot repair, the model passed history yet generalized at 2–8%.
- **Confidence calibration:** **ABSENT**. No probability/confidence is emitted with world-model predictions or backtests. Backtest percentages are reported, but they measure history fit, not calibrated probability of future correctness.

---

## 5. Confidence and sample-size caveats

- Bridge 36 held-out 3,600 steps are clustered by environment (100 steps × 36 models; 6 per family), not independent; the 72.3–79.9% range is a rough binomial interval and will be too narrow under clustering. Primary models are from 72 correlated model calls.
- Native 100 executed actions across 3 games are not a benchmark sample; they are bounded traces from one model (`gpt-6.3-astra`, `low` reasoning) on 3 games.
- No rare-event probability can be established in this budget. We claim only measured rates on these fixtures.

---

## 6. Verdict

**Hallucination prevention: PARTIAL / FAIL.**
- Schema's executable model + per-step mismatch check is a real **post-action containment** mechanism: native mispredictions were detected 100% on executed steps, and remaining plans were dropped.
- It does **not** prevent the first wrong physical action, does **not** provide UNKNOWN/confidence/abstention, and its main certification tool (backtest) has a demonstrated **false-confidence rate**: 2/4 primary and 6/7 budget-curve backtest-100% models failed held-out immediately.
- Bridge frozen-model silent hallucination was 76.3% at 12 actions and 28.0% at 32 actions; no evidence supports the <1% target. Native held-out hallucination rate was not measured.
