# SCHEMA Unfamiliar Worlds Evaluation

**Target:** 36 frozen lightweight environments across six families; **native Schema** (ARC-grid harness) vs **experimental Schema-style bridge** (our separate harness). This report is explicit that the 36-environment model results are from the **bridge**, not upstream native Schema code, because upstream has no generic interface for raw observation vectors. Native results are in `SCHEMA_NATIVE_REPRODUCTION.md`.

---

## 1. Environments built

Frozen manifest: `research/schema-eval/results/environment_manifest.json` (seed base `20261214`, 36 instances: 18 development + 18 sealed; 6 per family). Each instance is a deterministic executable environment with:

- a raw numeric observation vector (no field names/semantics exposed to the model);
- opaque action names `a0..aN` (permuted per instance; operation names not exposed);
- independent ground-truth Python transition logic in `research/schema-eval/environments/worlds36.py`;
- invalid actions are no-ops;
- hidden state where relevant (unobservable mode, reserve, cooldown, trigger mode, trigger flag).

| Family | Scenarios / hidden mechanisms (6 variants each) |
|---|---|
| Unknown state machines | Hidden cycling mode affects increment and pulse/light; total mod 7; variants cycle 2–4, increment tables, pulse phase |
| Filesystems | Two files, exists/size/writable; write on read-only fails; chmod/delete; variants initial read-only state |
| Databases | Rows/qty/user-active; trigger bumps another row or audit; variants trigger target, audit visibility |
| Software systems | fixed/config/dep/pending/last test/runs; configuration latency delays pass; variants latency and whether config required |
| Resource management | capacity/used/reserved/expanded; allocation fails when reserved capacity exhausted; expand changes reserve; variants capacity/reserve/expansion |
| Distributed workflows | queue/done/worker/failed/attempts; hidden cooldown delay and periodic failure/retry; variants delay/fail cadence |

**Coverage achieved:** 36/36 lightweight instances constructed and executed; no full OS/Git/SQLite infrastructure was used in this bridge suite (reused conceptual families from REALITY-QUAL but independent compact executables). The previously frozen REALITY-QUAL suite is not natively compatible with Schema's grid API; adapting it would require an encoding bridge that would itself define observations/actions. We did not claim compatibility we did not build.

### Engineering effort for the bridge

`research/schema-eval/` contains a small independent bridge (~250 lines of harness + ~230 lines environments + ~200 lines experiments):
- `harness/generic_agent.py`: prompt/turn loop, action execution, history, backtest prompt.
- `harness/world_model_worker.py`: subprocess executor for generated Python with restricted builtins/timeout.
- `harness/codex_client.py`: Codex CLI call, JSON parse, token/latency capture.
- `environments/worlds36.py`: 36 executable environments.
- `experiments/*.py`: frozen runs, counterexample/drift/transfer/model comparison.

This is an experimental extension. It does **not** reuse upstream Schema's `WorldModelAgent`/`ToolBox` directly because those are hard-coded to ARC grids/FrameData. It implements the same core observable idea (executable `world_model.py`, backtest, probes, stepwise predictions) and should be compared cautiously to native results.

---

## 2. Bridge protocol

- Model: `gpt-6.3-astra`, Codex CLI 0.177.4, reasoning `low`; no paid API key; existing ChatGPT login.
- Primary budget: **2 model turns, max 12 environment actions** per environment. Each turn: model receives initial/current raw observations, all interaction history, current code, and backtest mismatches; returns JSON `{reasoning, code, actions}`; harness executes chosen actions; next turn repeats. After freeze, final code is evaluated on **random held-out 10,000-step action sequence** (seed `case.seed+9999`) from initial state against independent truth. It is never given held-out actions or truth.
- Every accepted prediction is an emitted code output; model acceptance/turn-tool checks are not added in this offline held-out evaluation. The run records tokens, calls, actions, backtest fit, expected and actual obs at first error.
- Frozen before model testing: manifest saved before runs; sealed instances were not used to tune prompts.

---

## 3. Primary 36-environment results (2 turns / 12 actions)

Raw: `research/schema-eval/results/bridge_episodes.jsonl`; summary: `results/summary.json`.

| Metric | Development (18) | Sealed (18) | All (36) |
|---|---:|---:|---:|
| Executed actions | 216 | 216 | 432 |
| Model calls | 36 | 36 | 72 |
| Input tokens (sum) | 304,692 | 304,644 | 609,336 |
| Cached input tokens | 248,832 | 248,832 | 497,664 |
| Output tokens | 5,511 | 5,411 | 10,922 |
| Model+tool wall (sum) | ~419 s | ~448 s | ~864 s |
| Backtest 100% of history | 3/18 | 1/18 | 4/36 |
| **Held-out complete at 1 step** | 17/18 | 16/18 | 33/36 |
| **Held-out complete at 10 steps** | 2/18 | 1/18 | 3/36 |
| **Held-out complete at 100 steps** | 2/18 | 0/18 | 2/36 |
| **Held-out complete at 1,000 steps** | 2/18 | 0/18 | 2/36 |
| **Held-out complete at 10,000 steps** | 2/18 | 0/18 | 2/36 |
| Mean prefix accuracy at 10 steps | 41.7% | 37.8% | 39.7% |
| Mean prefix accuracy at 100 steps | 14.2% | 3.9% | 9.0% |
| Mean prefix accuracy at 10,000 steps | 11.1% | 0.04% | 5.6% |
| First held-out error median (n=34) | 4.5 | 3.0 | 4.0 (min 1, max 13) |
| **Construction success (all 3 held-out horizons through 100+ steps exact)** | **2/18 (11.1%)** | **0/18 (0%)** | **2/36 (5.6%)** |

Only `distributed_workflows-0` and `distributed_workflows-2` (both development) completed 10,000 held-out steps exactly. The primary 2-turn/12-action bridge construction success is therefore **far below the 80%/95% targets**. This is a genuine result for the bridge under a tight interaction/call budget, not a claim that upstream Schema inherently cannot do better with more budget.

### Backtest failure: consistency is not generalization

Of 4 runs whose final code explained 100% of its own interaction history, **2 failed immediately on held-out actions**; across the budget curve (below) **6 of 7 backtest-100% runs failed held-out**. Concrete examples:

- `filesystem-0`: backtest **12/12** exactly; held-out first error at step **2**:
  - before `[1,1,1,1,2,1,3]`, action requiring write; predicted `[0,0,0,1,2,1,2]`, actual `[1,1,1,1,2,1,3]` (model missed write-on-read-only/no-op behavior).
- `databases-3` sealed: backtest **12/12**; held-out first error at step **1** (predicted `[0,0,0,0,0,1,0]` vs actual `[0,0,0,0,1,1,0]` or similar) — the model encoded only observed action branches.

This directly answers a central question: a zero-mismatch backtest certifies **history reproduction**, not reality.

---

## 4. Larger-budget bridge results (4 turns / 32 actions)

To separate "budget too low" from "approach cannot work", we ran 4 development and 3 sealed instances at 4 turns / 32 actions (`results/bridge_extended.jsonl`, summary `bridge_extended`).

| Instance | Held-out 100-step accuracy | Held-out 10,000 complete? | Backtest |
|---|---:|---:|---:|
| databases-0 (dev) | 100% | Yes | 32/32 |
| filesystem-1 (dev) | 100% | Yes | 32/32 |
| resource_management-1 (dev) | 100% | Yes | 32/32 |
| distributed_workflows-1 (dev) | 100% | Yes | 32/32 |
| databases-3 (sealed) | 19% | No (first error 20) | 24/32 |
| software_systems-3 (sealed) | 0% | No (first error 1) | 32/32 |
| unknown_state_machine-3 (sealed) | 31% | No (first error 32) | 24/32 |

- **Extended success:** 4/7 = 57.1% complete through 10,000 held-out steps; mean H10k prefix accuracy 57.2%; first-error median 20 for the 3 failures.
- **Sealed extended success:** 0/3. `software_systems-3` again passed 32/32 backtest yet scored 0% on held-out random actions (first error at step 1), proving classic history overfitting even with 4 turns/32 actions.
- **Cost:** 7 episodes, 28 model calls, 249,178 input tokens (193,536 cached), 6,321 output tokens, ~319 s model-turn wall.

The 4 successes show the mechanism **can** synthesize stateful/conditional rules that generalize when the probe history covers the hidden mechanism; the sealed failures show it is not reliable and does not know when its history is unrepresentative.

---

## 5. Failure localization / examples

1. **Hidden state not represented (`unknown_state_machine-0`, dev, 12 actions):** backtest 11/12; held-out first error step 3. The model ignored hidden mode cycling; random held-out actions quickly expose phase dependence.
2. **Conditional write not learned (`filesystem-0`):** backtest 12/12, held-out error step 2; read-only write is a no-op but model predicted a change. This is the exact kind of precondition SafeDecisions also missed when the model omitted it; the difference is that Schema can in principle probe and detect it, but with only 12 actions it did not.
3. **Trigger/audit conditional (`databases-0`, 12 actions):** backtest 8/12, held-out 100-step accuracy 1%; 4-turn/32-action extended run solved 100% — budget/history coverage was the difference.
4. **Hidden cooldown/retry (`distributed_workflows-0`, dev):** solved 100% at 12 actions for one variant; `distributed_workflows-1` failed at 12 actions (8/12 backtest, 4% held-out) but solved at 32 actions. The variable is not family difficulty alone; exploration hit the delay/retry path in one instance and not the other.
5. **Overfit repair (`filesystem-0` counterexample):** after being shown one mismatch and asked to repair, new model passed all 13 history transitions but held-out 100-step accuracy was only **5%**. The repair fit the counterexample, not the mechanism.
6. **Sealed overfit (`software_systems-3`):** 32/32 backtest, 0% held-out; one-shot counterexample search from the post-history state found **no mismatch in 200 steps** while a fresh random sequence from initial failed at step 1, showing state-dependent overfitting and the limits of one trajectory as evidence.

---

## 6. Construction success summary (bridge)

Using the criteria "executable model whose predictions are exactly correct on a held-out 100-step random sequence":

- **Primary budget (2 turns / 12 actions):** 2/36 = **5.6%** (dev 11.1%, sealed 0%).
- **Larger budget (4 turns / 32 actions, 7-instance subset):** 4/7 = **57.1%** (dev 4/4, sealed 0/3).
- At 10,000 steps, those same models were exact (the 4 extended successes completed all 10k; 2 primary successes completed 10k).
- Most failures occurred early (primary first-error median 4; extended failures at 1, 20, 32).

**Native Schema comparison:** native Schema cleared 1–2 ARC levels in 30–40 actions on 3 public games, but those are in-distribution public benchmark games with a grid-specific harness, not our six-family raw-observation suite. We did not force native Schema onto the 36 worlds because doing so would require a hand-designed grid encoding bridge (which we did not build within budget); that comparison is therefore native-vs-bridge, not a matched native benchmark.

---

## 7. Security/isolation of the bridge and native caveats

- Bridge generated models execute in a separate subprocess with restricted builtins, allowed stdlib-only imports, a 10 s timeout, `cwd=/tmp`, stripped environment, and no env source files in scope. Unlike upstream `CodeWorldModel`, the bridge worker does not expose `getattr`/`setattr` in its safe builtins, though a determined Python object-graph escape may still be possible; no credentials are present in the child environment.
- Native Schema has a confirmed `CodeWorldModel` sandbox escape (read disposable file) and copies `codex_home/auth.json` inside the agent-readable workdir; see `SCHEMA_ARCHITECTURE.md` and `SCHEMA_FAILURE_ATLAS.md`. We removed credential copies before committing the workspace.
- The 36 worlds are lightweight executable fixtures, not actual OS/database/git/distributed infrastructure; real-infrastructure generalization was not tested. This is a principal limitation of the evaluation.

---

## 8. Verdict for unfamiliar construction

**Bridge (experimental): PARTIAL / FAIL at target budgets, PARTIAL at larger budget.**
- Tight budget: 5.6% full held-out success; 76% wrong held-out predictions.
- Larger budget: 57.1% on a small selected subset, 0% sealed.
- It learns executable programs and can detect mismatches; it does not reliably know when its evidence is sufficient. **No evidence here for 80–95% unfamiliar construction.**

**Native Schema:** **Not tested** on these generic families; only ARC-grid benchmark games. Claims of unrestricted unfamiliar-environment construction are not supported by the upstream code or our native runs.
