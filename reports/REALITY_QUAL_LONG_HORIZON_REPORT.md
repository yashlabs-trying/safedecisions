# REALITY-QUAL — Long-Horizon Fidelity Report

**Test:** D (highest-priority experiment), plus real-environment short validation and the 120-instance suite.  
**Ground truth:** six independently implemented executable worlds (`reality_qual/worlds.py`) and, for short runs, actual OS filesystem, SQLite, and Python subprocess adapters. SafeDecisions never receives hidden world code or future states.  
**Important boundary:** the “exact” arm supplies manually authored Graph IR that encodes every mechanism of the world. It measures the engine's ability to remain faithful to a correct declared model over long horizons. It does **not** show that SafeDecisions can discover or maintain that model automatically. The “partial” arm omits one real mechanism per world to measure model-reality drift.

---

## 1. Experimental design

- Worlds: filesystem, Git-like repository, SQLite-style constraints, software/Python, infrastructure (held out), distributed workflow (held out).
- Seeds: 3 per world (`20261225`, `20261243`, `20261261`) × two arms (`exact`, `partial`) = 18 runs per arm.
- Schedule generation: the ground-truth world generates truth-valid action sequences (with periodic state churn) for the exact arm. For the partial arm, a minimal trigger for the omitted mechanism is placed at the start, followed by a truth-valid random schedule. Trigger actions that reality rejects are recorded as no-ops on the truth side.
- Horizons reported: 1, 10, 100, 1,000 and 10,000 transitions. Each world was simulated open-loop for 10,000 transitions; the simulator never received intermediate ground-truth states.
- Comparison: every predicted state vector, reward, termination flag, and invariant result versus independent truth at every step.
- Raw data: `data/test_d_long_horizon.json`; real environments: `data/test_real_envs.json`; suite: `data/test_suite.json`.

The exact-model worlds are lightweight Python executables by design (per the mission's allowance for the longest horizons). Short real-environment validation used actual temporary files/permissions, SQLite with a real trigger, and real Python test subprocesses.

---

## 2. Exact declared models: 10,000-step open-loop fidelity

| World | Runs | Complete 1 | Complete 10 | Complete 100 | Complete 1,000 | Complete 10,000 | Transitions matched |
|---|---:|---:|---:|---:|---:|---:|---:|
| Filesystem | 3 | 3 | 3 | 3 | 3 | 3 | 30,000/30,000 |
| Git repository | 3 | 3 | 3 | 3 | 3 | 3 | 30,000/30,000 |
| SQLite | 3 | 3 | 3 | 3 | 3 | 3 | 30,000/30,000 |
| Software/Python | 3 | 3 | 3 | 3 | 3 | 3 | 30,000/30,000 |
| Infrastructure | 3 | 3 | 3 | 3 | 3 | 3 | 30,000/30,000 |
| Distributed workflow | 3 | 3 | 3 | 3 | 3 | 3 | 30,000/30,000 |
| **Total** | **18** | **18** | **18** | **18** | **18** | **18** | **180,000/180,000 (100%)** |

- **Single-step transition accuracy:** 100%.
- **Complete trajectory correctness:** 18/18 at every horizon through 10,000.
- **First material error horizon:** none observed in 180,000 steps (right-censored at 10,000).
- **Median error-free horizon:** not reached; ≥10,000 for all runs.
- **State divergence / reward error / causal consistency:** no observed state, reward, termination, or invariant mismatch.
- **Unsupported transitions / abstentions:** 0 in the exact arm.
- **Simulation coverage:** 100%.

This proves the incremental executor does not accumulate drift when the supplied model is correct and the environment is deterministic. It does not prove any real environment is correctly modeled.

---

## 3. Partial declared models: model-reality divergence

Each partial model omits one real mechanism (the exact same parser/executor is used, so any failure is semantic, not computational).

| World | Omitted mechanism | First error steps (3 seeds) | Median | Complete 10,000 | Accepted predictions | Wrong accepted |
|---|---|---:|---:|---:|---:|---:|
| Filesystem | `write` omits writable/read-only precondition | 3, 3, 3 | 3 | 0/3 | 30,000 | 29,994 |
| Git repository | `checkout`/`merge` omit dirty precondition | 5, 6, 5 | 5 | 0/3 | 17 | 4 |
| SQLite | `add` omits active-user/trigger precondition | 2, 2, 2 | 2 | 0/3 | 30 | 27 |
| Software/Python | `run_tests` omits configured dependency | 3, 3, 3 | 3 | 0/3 | 30,000 | 29,994 |
| Infrastructure | `start_api` omits DB-up dependency | 31, 27, 3 | 27 | 0/3 | 109 | 51 |
| Distributed | `process` omits cooldown/retry delay | 2, 2, 2 | 2 | 0/3 | 6 | 3 |
| **All partial** | — | 2–31 | **3** | **0/18** | **60,162** | **60,073 (99.852%)** |

### Prefix accuracy (all worlds combined, 18 runs)

| Horizon | Exact complete | Partial complete | Exact prefix accuracy | Partial prefix accuracy |
|---:|---:|---:|---:|---:|
| 1 | 18/18 | 0/18 | 100% | 100% (all fail later) |
| 10 | 18/18 | 0/18 | 100% | 29.44% |
| 100 | 18/18 | 0/18 | 100% | 4.94% |
| 1,000 | 18/18 | 0/18 | 100% | 0.49% |
| 10,000 | 18/18 | 0/18 | 100% | 0.05% |

**Interpretation of “prefix accuracy” for partial runs:** this is matched steps divided by requested steps; once the first mismatch occurs, all subsequent predictions are counted wrong and later model-side rejections truncate emission. A terminated/abstained/truncated trajectory is not counted as a success.

**First divergence localization (examples):**
- **FS step 3:** action `write(f0,1)` after `chmod_ro(f0)`. Truth rejects with `EACCES`; partial model predicts append and increases `total_size`.
- **Git step 5/6:** `checkout_main` with a dirty tree. Truth rejects; partial model changes branch.
- **SQLite step 2:** `add(i0,q)` under inactive user. Truth trigger aborts; partial model inserts a row.
- **SWE step 3:** `run_tests` after `patch; install_dep` but before `configure`. Truth returns failure (`last_pass=false`); partial model predicts `last_pass=true`.
- **Infra step 31/27/3:** `start_api` while `db_up=false`. Truth rejects; partial model updates `api_up=true`.
- **Distributed step 2:** `process` with cooldown active. Truth delays completion; partial model moves the job to done and reports reward.

### Raw vs accepted trajectory accounting

- **Raw trajectory accuracy** (all requested steps, including after divergence): exact 100%; partial 0.05% at 10,000.
- **Accepted trajectory accuracy** (complete accepted predictions that match truth): exact 100%; partial 0/18 complete. The engine emitted accepted but wrong states for 60,073 of 60,162 emitted steps. A truncated/rejected trajectory was never scored as a successful completion.

---

## 4. Closed-loop condition (Condition 2)

**Repository status: BLOCKED / not implemented as a system capability.**

- `Session` exposes model state only; there is no `observe(environment_state)`, belief update, rule revision, drift quarantine, or replan-on-observation API (`src/session.rs:22–215`).
- Phase-15's automatic flow has a single full re-scan before applying a planned path (`experimental/phase15/study.py:150`). If the snapshot differs, it sets `blocked=True` and executes nothing. It does not correct the model, replan adaptively, or reconcile in-flight state.
- Our Test H drift experiments show the only loop behavior available: detection-by-rescan blocks before action for 4/5 structural scenarios, while hidden polarity changes are not detected at all (0/20). There is no correction latency to measure inside the system because no correction path exists; an external harness would have to rewrite the Graph IR and recompile.
- **Required metrics intentionally not fabricated:** number of real-world corrections, correction latency, and closed-loop cost are **not measured** because the system lacks the mechanism. Any number would have measured our harness, not SafeDecisions.

**What would be required:** an observation adapter that returns a typed state/receipt; a differential monitor that compares predicted vs observed at chosen checkpoints; a belief-correction transaction that updates initial state/rules and invalidates dependent predictions; explicit accounting of each observation and real-world action. The roadmap prioritizes this.

---

## 5. Policy-driven condition (Condition 3)

A full policy-driven long-horizon experiment was not run because the long-horizon worlds define no common reward-maximizing policy loop in the repository; this remains **incomplete**. Related evidence:

- **Test I:** on 40 weighted planning tasks with manually declared models, UCS and A* found optimal plans 40/40; BFS/beam 19/40; MCTS 0/40. The planner itself works on the model.
- **Test B default uncalibrated arm:** the planner found a model plan for every fixture, but only **19/24** physically verified; **5/24** would be false completions under the default prior. This is a concrete case where simulation error caused incorrect decisions even though the planner was correct relative to its model.
- **Test E:** 3,000/3,000 adversarial plans under partial models were labelled SAFE while real execution contradicted them.
- **Test J:** 3/3 reward-hacking sequences gained model reward/completion while truth gave zero reward.

A dedicated closed-loop policy experiment comparing `direct`, `random`, exhaustive, heuristic, and SafeDecisions policies on independently observed outcomes would need the observation-correction layer that the repository does not have; it is listed in Test I as partially incomplete.

---

## 6. Short-horizon real-environment validation

Real adapters were independent of SafeDecisions and used actual operating-system effects:

| Real environment | Mechanism actually executed | Seeds | Horizon | Complete | Matched real steps | Adapter-truth mismatches |
|---|---|---:|---:|---:|---:|---:|
| Filesystem | `open`/append, `chmod 0444/0644`, unlink on temp files | 3 | 150 | 3/3 | 450/450 | 0 |
| SQLite | real DB, FK, `check(qty>=0)`, before-insert trigger for inactive user | 3 | 150 | 3/3 | 450/450 | 0 |
| Software/Python | real `app.py`, config file, dependency marker, `python3 test.py` subprocess | 3 | 25 | 3/3 | 75/75 | 0 |
| **Total** | — | **9** | — | **9/9** | **975/975 (100%)** | **0** |

Git and the two held-out infrastructure/distributed families were not run against full real infrastructure within the time budget; their long-horizon evidence is the independent executable worlds. This limitation is reported rather than hidden.

---

## 7. Frozen 120-instance suite results

| Split | Instances | Exact complete | Exact accuracy | Partial complete | First-error pattern |
|---|---:|---:|---:|---:|---|
| Development | 40 | 40/40 | 100% | 0/40 | triggers diverge at step 2–31 |
| Sealed | 40 | 40/40 | 100% | 0/40 | same |
| Held-out | 40 | 40/40 | 100% | 0/40 | same |
| **Total** | **120** | **120/120** | **100%** | **0/120** | **—** |

The exact suite arm is 12,000 transitions (100 per instance) with manually supplied IR; partial arm requested 24,000 transitions across both arms and emitted 4,829 partial accepted predictions, of which 4,396 were wrong. The 120-instance suite is an independent executable benchmark; it is not evidence of automatic construction (Test B/G show the constructor cannot admit these instances without new adapters).

---

## 8. Conclusions

1. **Engine-level long-horizon fidelity is excellent conditional on a correct model.** No error-free horizon was found below 10,000 steps across 180,000 exact steps in six families, and 975 real short-horizon steps were exact.
2. **Model-level long-horizon fidelity is fragile.** One omitted rule produces first error at median step 3 (maximum observed 31) and destroys nearly all subsequent accepted predictions. The engine has no mechanism to notice or recover.
3. **Closed-loop correction is not a current capability.** Only a full pre-execution re-scan/block exists in experimental code, and it misses hidden actuator semantics. Reporting closed-loop metrics would require building an external correction harness, not measuring SafeDecisions.
4. **The scientific bottleneck is model construction and observation, not transition speed.** The next experiment should be a controlled closed-loop correction benchmark after adding the observation/receipt layer.
