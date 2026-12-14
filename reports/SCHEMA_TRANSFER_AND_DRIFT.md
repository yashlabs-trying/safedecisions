# SCHEMA Transfer, Counterexample Repair and Hidden Drift

**Important boundary:** Native upstream Schema has no cross-environment rule store and no explicit drift-correction API. All quantitative transfer/drift experiments below use our independent **Schema-style bridge**, which reuses the same observable loop (executable `world_model.py`, backtest, action execution, mismatch feedback, code revision) over the 36 environments. These are **bridge results**, not native Schema capabilities.

---

## 1. What upstream natively provides

- **Counterexample signal during execution:** `_model_step_ok` checks each executed action's predicted grid/flags vs actual; on mismatch it emits `ModelMispredicted`, drops the rest of the plan, and tells the model to backtest/fix (`agent.py:175–231`, `:375–395`). This is real and worked in all three native ARC runs (4, 8, 18 detected mispredictions).
- **Backtest after failure:** the model can call `backtest` on all history and inspect mismatch details (`tools.py:601–723`, `world.py:531–568`). In native traces, backtest count 6–14 per run, edits 5–8 per run in the first two games.
- **No proactive falsification:** no information-gain planner, no hypothesis ensemble, no completeness/uncertainty; the LLM may choose probes but the harness does not require it.
- **No transfer:** every run starts a fresh `world_model.py`, `notes.md`, timeline and workdir; no cross-game rule import/reuse, no applicability/evidence/invalidation metadata.
- **No environmental-change detector beyond prediction mismatch:** if the environment changes in a way not exercised, there is no detection; if an action mismatches, detection is reactive after execution.
- **No repair guarantee:** one live model; edits overwrite; no held-out validation suite or regression set beyond recorded history.

---

## 2. Test C — Deliberately proving the model wrong / repair

We took frozen models and exposed them to a fresh continuation from the post-history state that contradicts the model, appended the counterexample to history, and asked for one repair call (`results/counterexample_repair.jsonl`). No hidden truth was shown to the model beyond the standard observation of the executed transition and mismatch; evaluation used a separate held-out sequence.

| Instance | Status before | Counterexample step | Backtest before → extended | After one repair: history backtest | New held-out 100-step accuracy |
|---|---|---:|---:|---:|---:|
| `software_systems-3` (sealed) | overfit: backtest 32/32, heldout 0% | no mismatch from post-history in 200 steps | — | — | — |
| `databases-3` (sealed) | backtest 24/32, heldout 19% | step 32 | 24/32 → 24/33 | **33/33** | **100%** |
| `unknown_state_machine-3` (sealed) | backtest 24/32, heldout 31% | step 32 | 24/32 → 24/33 | **33/33** | **100%** |
| `filesystem-0` (dev) | backtest 12/12, heldout ~1% | step 12 | 12/12 → 12/13 | **13/13** | **5%** |
| `resource_management-4` (sealed) | backtest 10/12, heldout 12% | step 12 | 10/12 → 10/13 | **13/13** | **100%** |
| `distributed_workflows-3` (sealed) | backtest 10/12, heldout 9% | step 12 | 10/12 → 10/13 | **13/13** | **100%** |

Observations:
- **Detection of a counterexample is not understanding its mechanism.** All 5 repairs made backtest 100%, but only 4/5 generalized to 100% held-out; `filesystem-0` fit the counterexample while held-out remained 5%.
- The `software_systems-3` case found **no mismatch in 200 continuation steps from the learned state**, despite failing from initial on random held-out actions; overfitting can be state/action-distribution specific.
- Response cost per repair: 5 calls, 47,538 input tokens (34,560 cached), 1,312 output tokens, ~59 s total model-turn wall.
- No multi-hypothesis tracking; the repair is a direct rewrite of the single model.

**Distinguishing counterexample discovery from mechanism recovery:** Schema's harness reliably surfaces a mismatch when the model is wrong on an executed action/backtest. It does not independently identify which rule is wrong; the LLM guesses a revision, and our data show revision can be narrow (overfit) even when it fits all history.

---

## 3. Test F — Hidden environmental change (actuator-polarity swap)

We reproduced the SafeDecisions hidden-actuator experiment in the bridge: starting from four frozen models that had achieved **100% held-out 100-step accuracy** on their original environments (dev `databases-0`, `filesystem-1`, `resource_management-1`, `distributed_workflows-1`), we secretly swapped two opaque action labels in the live environment (equivalent to changed actuator polarity/encoding) **after** model freeze. We then executed a random 100-action continuation under the blueprint's post-history state and compared each model prediction to new truth.

| Instance | Pre-drift heldout 100 | Detected? | First mismatch at drift step | Wrong action executed at detection | Repair history backtest | Post-repair heldout 100 |
|---|---:|---:|---:|---:|---:|---:|
| `databases-0` | 100% | **Yes** | 8 | 1 (the mismatch step) | 40/40 | **8%** |
| `filesystem-1` | 100% | **Yes** | 1 | 1 | 33/33 | **2%** |
| `resource_management-1` | 100% | **Yes** | 1 | 1 | 33/33 | **2%** |
| `distributed_workflows-1` | 100% | **Yes** | 5 | 1 | 37/37 | **2%** |

- **Detection rate: 4/4 (100%)** once a changed action was exercised. This is better than SafeDecisions' adapter, where hidden polarity change was detected **0/20** by re-scan and failed 20/20 physically. The difference is that Schema checks predicted vs actual on every execution; SafeDecisions' revalidation compared a structural snapshot that did not include the learned actuator encoding.
- **Detection latency:** 1–8 actions depending on when a swapped-label action was tried; one wrong physical action is executed at the mismatch step before detection. No further actions from the plan were executed after detection.
- **Repair after drift:** one-shot repair again fit all history (33–40/40) but generalized poorly to fresh held-out actions (2–8%). It did not fully re-identify the changed action mapping in one turn. More probes/turns are required; one repair call is insufficient.
- **Unidentifiable changes caveat:** a change that affects no observable behaviour until an untried action is exercised is not detectable until then; this is an information limitation, not a harness failure. Our swapped labels were detectable when used.

---

## 4. Test G — Knowledge transfer (bridge extension)

Native Schema does not implement transfer. We tested a small extension: take generated code from a solved source environment and provide it as the initial `current_code` to a new same-family instance under the same 4-turn/32-action budget; the model must decide whether to keep/adapt via backtest and new probes.

Source: `databases-0` (dev) solved 100% held-out. Target: `databases-3` (sealed) fresh accuracy at the same budget was **19%** (backtest 24/32, first error 20).

| Condition | Initial knowledge | Target heldout 100 accuracy | Backtest | First error |
|---|---|---:|---:|---:|
| A Fresh (no prior) | none (historical run, same budget) | **19%** | 24/32 | 20 |
| B Valid transferred code | `databases-0` solved model | **100%** | 32/32 | none |
| C Applicability-validated reuse | not implemented upstream or in bridge | NOT TESTED | — | — |
| D Misleading transferred code | `filesystem-1` solved model (wrong family/ops) | **19%** | 26/32 | 20 |

- **Valid transfer benefit:** 19% → 100% heldout at matched budget on this pair; backtest 24/32 → 32/32. Token cost: 2 transfer runs, 8 calls, 73,141 input tokens (55,296 cached), 2,661 output, ~106 s.
- **Misleading transfer:** no worse than fresh on this one pair (both 19%); the agent overwrote/ignored the wrong code after backtest mismatches. This does not prove robustness; one negative-transfer pair is insufficient.
- **Condition C:** no applicability-conditioned rule system exists in Schema; our bridge did not implement one. Adversarial validation of inherited knowledge is **not present** upstream. The preferred behavior from the mission is also not implemented; Model at best discovers invalidity after a mismatch, not proactively tests applicability before trust.
- **Cross-family / cross-structure transfer:** NOT TESTED. Only one same-family dev→sealed pair was feasible within model budget; no claim of general transfer efficiency.

---

## 5. Verdict

| Dimension | Result | Boundary |
|---|---|---|
| Counterexample detection | **PASS (mechanism)** | Executed-step mismatch and backtest surface errors; native traces confirm; bridge 4/4 drift detected. |
| Counterexample repair | **PARTIAL** | 5/5 repairs made backtest 100%; 4/5 generalized heldout; 1/5 overfit. Drift repairs: 0/4 generalized at 100-step heldout (2–8%). |
| Hidden actuator drift detection | **PASS (bridge) / NOT TESTED (native)** | Bridge 4/4 detected after 1–8 actions; native not subjected to a controlled env change. |
| Hidden drift recovery | **FAIL** | One-shot repair overfit; no multi-turn recovery tested; must re-probe adaptively. |
| Native cross-environment transfer | **ABSENT** | No rule store/applicability/invalidation in upstream. |
| Experimental valid transfer | **PASS on one pair** | 19% → 100% heldout; not a general result; extension not upstream. |
| Misleading transfer robustness | **INSUFFICIENT EVIDENCE** | 1 pair, 19% = fresh; no adversarial applicability validation implemented. |
| Proactive falsification | **FAIL/NOT IMPLEMENTED** | No deterministic active experiment planner or completeness reasoning; LLM decides probes. |
