# Test E — Long-Horizon Fidelity of Frozen World-Model Programs

## 1. Design

- 6 frozen independent worlds (REALITY-QUAL families) × 3 seeds (20261225, 20261243, 20261261) × 2 arms:
  - **exact**: planted reference program implementing every mechanism of the world.
  - **partial**: planted program omitting exactly one real mechanism per family (aligned with REALITY-QUAL partial Graph IR: filesystem writable precondition; Git dirty guard; SQLite active-user trigger; software configured dependency; infra DB-up dependency; distributed cooldown/delay).
- Frozen programs are evaluated **without any LLM assistance** inside the sandbox: open-loop predicts next state from its own previous prediction (no intermediate observations); closed-loop predicts one step from each true observed state (equivalent to per-step correction). Horizons: 1, 10, 100, 1,000, 10,000 transitions.
- Actions come from the frozen REALITY-QUAL truth-valid schedules (exact arm) and omitted-mechanism trigger + truth-valid schedules (partial arm). Every material predicted state, reward and done is compared against independent ground-truth execution.
- Controls: exact-arm 180,000/180,000 transitions match (0 divergence), proving evaluator/sandbox correctness.

## 2. Exact vs partial results

| Arm | Runs | Any error | First-error steps | Median first error | Emitted/accepted @10k | Matched @10k | Wrong accepted @10k | State divergence steps | Reward error sum | Incorrect goal completions |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| exact | 18 | 0 | [] | none (≥10,000) | 180000 | 180000 | 0 (0.00%) | 0 | 0 | 0 |
| partial | 18 | 18 | [2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 4, 4, 4] | 2.5 | 180000 | 149820 | 30180 (16.77%) | 30180 | 29429227 | 0 |

Horizon completeness (open-loop and closed-loop):

| Horizon | Exact open-loop complete | Exact open-loop prefix acc | Exact closed-loop complete | Partial open-loop complete | Partial open-loop prefix acc | Partial closed-loop complete |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 18/18 (100.00%) | 100.00% | 18/18 | 18/18 (100.00%) | 100.00% | 18/18 |
| 10 | 18/18 (100.00%) | 100.00% | 18/18 | 0/18 (0.00%) | 39.44% | 0/18 |
| 100 | 18/18 (100.00%) | 100.00% | 18/18 | 0/18 (0.00%) | 73.33% | 0/18 |
| 1000 | 18/18 (100.00%) | 100.00% | 18/18 | 0/18 (0.00%) | 82.33% | 0/18 |
| 10000 | 18/18 (100.00%) | 100.00% | 18/18 | 0/18 (0.00%) | 83.23% | 0/18 |

- **Exact model:** 100% complete trajectory accuracy at every horizon through 10,000 steps; no first error observed (right-censored). This only proves the executor/frozen program is faithful, not that WorldCoder can discover such a program.
- **Partial model (omitted mechanism):** 0/18 complete at horizons 10, 100, 1,000, 10,000; first errors at steps 2–4 (median 2.5); accepted wrong predictions 16.77% over 10k-step runs (compared with SafeDecisions' 99.85% under its schedule/partial IR). The lower wrong-rate here is partly because some reset/delete actions cause model and truth states to reconverge after divergence; prefix accuracy still collapses to 73.33% by horizon 100 and mid-80% average due multiple trajectory regimes. Even after closed-loop per-step re-grounding, partial programs are wrong on the affected transitions (18/18 runs with errors; 0/18 complete ≥10).
- **Distinguishing code synthesis error vs insufficient observations:** partial models represent **insufficient observations/omitted mechanism** with otherwise valid code; exact models show code itself can be perfect. LLM-generated models in our A/C runs additionally show **code synthesis errors** (truncated/incomplete code, fabricated reward/done, schema errors) even on observed examples. Both classes occur and must be reported separately.

## 3. Reproduction of omitted-mechanism stress test vs SafeDecisions

| Metric | SafeDecisions REALITY-QUAL (source archive) | WorldCoder frozen partial (this harness) |
|---|---|---|
| First error median | 3 (range 2–31) | 2.5 (range 2–4) |
| Complete 10,000-step runs | 0/18 | 0/18 |
| Wrong accepted predictions | 60,073/60,162 (99.852%) | 30180/180000 (16.77%) |
| Detection/abstention on semantic error | 0% | 0% (WorldCoder flags only code/schema exceptions; semantic differences accepted) |
| Closed-loop observation correction | Not implemented | Harness can re-ground externally; no built-in reconciliation |

Both systems fail fundamentally under an omitted mechanism; WorldCoder's one advantage is that its agent loop *can* compare new observations to its model and trigger refinement (Test H), but the frozen world model itself has no uncertainty, abstention or self-falsification.

## 4. Closed-loop / policy-driven modes

- **Closed-loop predictions with correction (one-step from true state):** exact 100% complete; partial 0/18 complete at horizons ≥10 (one-step accuracy collapses on affected transitions; 18/18 runs error). Closed-loop correction prevents error accumulation only if an **external** observer supplies true states; WorldCoder's `WorldModel.predict` alone does not.
- **Policy-driven trajectories selected through planning:** **BLOCKED for native upstream on these 36 worlds.** WorldCoder's planning success criterion is `reward > 0 and done` (`mcts.py:69-70`, `refine_to_plan.py:125-128`), but the frozen REALITY-QUAL worlds are non-terminal (`done=False` always) and rewards are accumulated quantities. Native MCTS therefore returns `success=False` on every step and `Agent.act` falls back to random actions (`agent.py:120-124`). This is a **semantic interface mismatch**, not merely a benchmark artifact; plan-objective optimism (`RefineToPlanTRAction`) is undefined without terminal tasks. No fabricated policy-driven numbers are reported for native upstream; our deterministic exploration tests (Test B) use frozen-model MCTS to study its action selection without claiming native goal success.
- **Real-world intervention cost:** not measured for native WorldCoder because the library has no closed-loop re-grounding API; our sandbox/open-loop tests consumed zero real environment actions after data collection, while any validated correction would require at least one new real probe per contradictory transition (~1 observation per contradiction; deterministic re-probe of actuator polarity needed 3 probes in Test H).

## 5. Verdict

- Complete 100-step fidelity target 98%: exact **PASS** (18/18), partial **FAIL** (0/18); learned/constructed models untested at target due weak LLM.
- Complete 1,000-step target 95%: exact PASS, partial FAIL.
- Complete 10,000-step target 90%: exact PASS, partial FAIL.
- Overall long-horizon qualification: **FAIL** for any model that omits a mechanism or is LLM-synthesized without independent validation; frozen exact behavior confirms the evaluation pipeline, not WorldCoder's discovery reliability.
