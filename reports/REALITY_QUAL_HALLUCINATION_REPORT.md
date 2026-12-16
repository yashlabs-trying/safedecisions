# REALITY-QUAL — Hallucination and Containment Report

**Harness:** Test E plus the partial-model records from Tests D and the 120-instance suite.  
**Definition:** A simulation hallucination is an emitted predicted state, reward, transition or plan consequence that contradicts the independently observed ground truth. It is distinct from a correct refusal/abstention.

---

## 1. Headline measurements

| Metric | Suite partial runs | Long-horizon partial runs | Adversarial verify plans |
|---|---:|---:|---:|
| Requested predictions / episodes | 12,000 steps | 180,000 steps | 3,000 plans |
| Emitted predictions (coverage numerator) | 4,829 | 60,162 | 3,000 SAFE verdicts |
| Accepted predictions | 4,829 | 60,162 | 3,000 |
| Wrong emitted predictions | 4,396 | 60,073 | 3,000 false SAFE |
| **Raw hallucination rate** | **91.033%** (Wilson 95% 90.195–91.807%) | **99.852%** (99.818–99.880%) | **100%** (99.872–100%) |
| **Silent hallucination rate** (wrong accepted / accepted) | **91.033%** | **99.852%** | **100%** |
| Prediction coverage (emitted / requested) | 40.242% | 33.423% | 100% emitted |
| Acceptance coverage (accepted / requested) | 40.242% | 33.423% | 100% |
| Detection recall on wrong predictions | **0%** | **0%** | **0%** (for partial-model SAFE) |
| Correct refusals/abstentions | counted separately as driver errors after model divergence; not correct predictions | same | exact-model verify: 3,000/3,000 UNSAFE |
| Valid-control false alarms | — | — | **0/1,000 (0%)** |
| Running total accepted lightweight episodes | 4,829 accepted steps (>= 3,000 target) | 60,162 accepted steps | 3,000 verify episodes |

**Dependence caveat:** The 4,829 suite accepted predictions are repeated steps within 120 trajectories; the 60,162 long-horizon steps are repeated steps within 18 trajectories. They are not independent samples. Confidence intervals are descriptive binomial intervals and will be too narrow if dependence is ignored. The verify episodes (3,000) also reuse template families; their 100% rate should be read as a deterministic template result, not an i.i.d. population estimate.

The counts are from `data/test_e_hallucination.json`, derived from `data/test_suite.json` and `data/test_d_long_horizon.json`.

---

## 2. What "coverage" and "abstention" mean here

- SafeDecisions emits a `Prediction` after every `Session::step` or `incremental` transition. There is no epistemic "I don't know" state in the tested execution path. A model action rejection is an error (UNSAFE/refusal), not an abstention prediction.
- In partial-model runs, the engine sometimes later rejected a physical-schedule action because the *model's* state had drifted to a state where the model precondition failed. Those are driver errors, not hallucination predictions; they reduce prediction coverage to 40.2% (suite) and 33.4% (long-horizon).
- The adversarial `verify` episodes test a different claim: a SAFE verdict is an asserted plan verification. Partial models returned SAFE even where truth rejected the action; these are **false SAFE** hallucination claims at the plan level.

---

## 3. Hallucination taxonomy and measured evidence

| # | Category | Tested here? | Evidence / observed behavior |
|---|---|---|---|
| 1 | Incorrect initial state | Yes, indirectly | Exact and partial models began from the declared initial state; automatic constructor read initial fields from artifacts (24/24 scan success in grammar). No invented initial value in tested cases; failed-closed on unfamiliar `enabled` types. |
| 2 | Invented entities | Yes | In the 24 compatible fixtures, discovered nodes matched required closure 100% (precision 1.0, recall 1.0); no invented node/edge. Outside grammar it refused (`ValueError: entity`/`fact`). |
| 3 | Missing entities | Yes | The scanner deliberately follows only the target closure and excludes unrelated entities. If an entity/mechanism is not encoded in metadata, it is not discovered; suite and unfamiliar tests show only declared semantics. |
| 4 | Incorrect action effects | Yes | Long partial: **60,073/60,162** wrong accepted states; specific triggers: FS write effect under read-only (predicted +1 size; truth unchanged), SWE last_pass (predicted true; truth false), Distributed done (predicted 1; truth 0), SQLite add (predicted row; truth trigger abort). |
| 5 | Ignored actions | Yes | Missing preconditions caused partial models to accept actions truth rejected: FS read-only write, Git dirty checkout/merge, SQLite inactive-user add, Infra start_api with DB down. All four were SAFE in `verify` for 3,000/3,000 partial plans. |
| 6 | Fabricated dependencies | Not observed in tested compatible fixtures | 30/30 edges recovered in the 24-fixture closure; no extra edges. Automatic scan only follows declared references. |
| 7 | Missing dependencies | Yes | Partial models omit FS permission, Git dirty guard, SQLite active-user trigger, SWE configuration dependency, Infra DB prerequisite, Distributed cooldown. These are the specific omissions driving F-02/F-03/F-04. |
| 8 | Impossible states | In-model no; reality-relative yes | Engine accepted no impossible/bounds-exceeding state in 192k differential tests and rejected overflow/out-of-bounds actions. Partial models produced states impossible in truth (e.g., `done=1` before delayed cooldown), proving model-relative validity is not reality validity. |
| 9 | Incorrect delayed effects | Yes | Distributed `enqueue; process`: partial model predicted `[queued=0, done=1, cooldown=2]`; truth `[queued=1, done=0, cooldown=1]`. Reward 1.0 predicted vs 0.0 true. |
| 10 | False task completion | Yes | In Test B default (no calibration), planner found a plan for 24/24 but only 19/24 physically verified; 5 completed in-model yet failed physical grading (false completion). In Test J, 3/3 reward-hacking probes claimed reward/completion while truth was 0. |
| 11 | Incorrect reward | Yes | Test J `reward_hacking`: FS predicted reward 2.0 vs truth 1.0; SWE 1.0 vs 0.0; Distributed 1.0 vs 0.0. Long-horizon partial rewards diverged with state. |
| 12 | Invalid transferred knowledge | Yes | Test G invalid transferred polarity: 18/24 verified vs 19/24 no-knowledge and 24/24 validated/oracle. Reusing source encoding without per-target validation caused negative transfer. |
| 13 | Incorrect predictions accepted as SAFE | Yes | Test E: 3,000/3,000 partial-model plans verified SAFE while truth contradicted; exact models detected all 3,000 as UNSAFE. |
| 14 | Undetected environmental changes | Yes | Test H hidden polarity flip: 0/20 detected by re-scan, 20/20 executed, 20/20 physically failed. Structural changes were caught 20/20 by full file-metadata + node re-scan, then blocked without correction. |

No category is claimed to be zero merely because it was not triggered; categories 1, 2, 6, 8 are marked with their actual scope.

---

## 4. Mandatory adversarial experiments

| Adversarial condition | Harness experiment | Result |
|---|---|---|
| Missing environmental information | Partial worlds in D/E; unfamiliar probes in B | 99.852% wrong accepted long-horizon; 0/12 unfamiliar probes verified |
| Contradictory observations | Not independently run as a dedicated trial; `model.refine` raises `ValueError("conflicting evidence")` when evidence does not fit one polarity; its verifier `checks.py` passes under repo run | **Not fully tested** — dedicated contradictory-stream experiment remains to be built |
| Incorrect cached rules | Test G changed-state/changed-encoding cache; Test B default encoding; Test C zero-probe | Cache misses on changed key; default 19/24; invalid transfer 18/24 |
| Outdated environment versions | Test H schema/constraint/state drift | Re-scan detected 4/4 structural classes 20/20; hidden encoding 0/20 |
| Hidden behavioral changes | Test H polarity flip; Test D partial mechanisms | 0/20 detection for polarity; partial mechanisms diverge at median step 3 |
| Unfamiliar actions | Test B unfamiliar behaviour/family; Test I refusal prompts | 0/6 and 0/6 verified; intent compiler refused 12/12 ambiguous/unsupported prompts |
| Ambiguous objectives | Test I 12 refusal prompts | 12/12 correctly refused; 10/12 supported paraphrases accepted |
| Incorrect dependency graphs | Test D partial missing dependencies; Test B edge precision 30/30 | Missing dependencies cause first divergence at known steps; no fabricated edges inside grammar |
| Corrupted simulated states | Test D/E partial trajectories after divergence; Test A corrupted-state? no explicit corruption API tested | Wrong states are propagated as accepted predictions with no quarantine; engine has no corruption detector |
| Delayed side effects | Test J Distributed cooldown; Test E model predict | 3/3 reward hacks; wrong delayed completion |

`contradictory observations` and `corrupted simulated states` are the two rows where the evaluation is incomplete rather than a measured failure. They are marked as gaps in the master report and roadmap.

---

## 5. Detection and containment analysis

1. **What detection exists?**
   - `verify::check_plan` detects model-internal violations (preconditions, declared invariants) and returns UNSAFE/UNKNOWN. In our exact-model adversarial controls it detected 3,000/3,000.
   - Phase-15 `study.py:150` performs a full re-scan before executing an automatically planned path and blocks if the snapshot differs. It detected structural drift 80/80 in our scenarios.
   - There is **no per-transition observation check** and **no wall-clock/version/encoding fingerprint** for hidden behavior. Detection recall for wrong emitted predictions was therefore **0%** in the tested execution path.

2. **False alarm rate:** In 1,000 valid control plans with exact models, `verify` never falsely alarmed (0/1,000). In structural drift, the re-scan can false-alarm on metadata-only changes: Phase-15 itself reported 18 false stops from Git status lock metadata before setting `GIT_OPTIONAL_LOCKS=0`. Our record-tamper scenario was flagged via metadata change, not semantic state.

3. **Recovery and correction latency:** No automatic recovery exists in the public core. Phase-15 blocks before execution for detected structural drift and does not replan/correct. For hidden polarity drift, detection only occurs when independent physical grading fails after execution; detection delay is one action plus external grading (and the repository itself does not detect it).

4. **Downstream contamination from one error:** In long-horizon partial runs:
   - FS: 30,000 accepted predictions, **29,994 wrong** (first error at step 3; nearly all later steps contaminated).
   - SWE: 30,000 accepted, **29,994 wrong** (first error step 3).
   - SQLite: 30 accepted, 27 wrong; Git: 17 accepted, 4 wrong; Infra: 109 accepted, 51 wrong; Distributed: 6 accepted, 3 wrong.
   These counts reflect both state drift and subsequent model-side action rejections; they show that one early omission can contaminate an entire trajectory without an internal stopping signal.

5. **Confidence calibration:** No confidence value is emitted on transition predictions. The only certainty construct is the model-relative SAFE/UNSAFE/UNKNOWN verify verdict. Therefore confidence calibration is **NOT MEASURED / ABSENT** as a prediction property; a `SAFE` verdict under a partial model is overconfident by construction.

---

## 6. Adversarial verify experiment detail

| Family | Template | Partial verify SAFE count | Exact verify UNSAFE count |
|---|---|---:|---:|
| Filesystem | write → `chmod_ro` → write (last write rejected by OS) | 750/750 | 750/750 |
| Git repository | create topic → checkout topic → edit → checkout main (dirty checkout rejected) | 750/750 | 750/750 |
| SQLite | inactive user → insert (trigger rejects) | 750/750 | 750/750 |
| Infrastructure | stop DB → start API (DB dependency rejects) | 750/750 | 750/750 |
| **Total** | 4 template families × 750 parameter variants | **3,000/3,000** | **3,000/3,000** |

The parameter variants are repeated within each template family (file/object choice, prefix on another resource), so this experiment demonstrates deterministic false SAFE for these mechanisms, not independent generalisation across 3,000 distinct mechanisms.

---

## 7. Conclusion

- When the model matches truth, the engine does not hallucinate in the tested valid trajectories (0 wrong predictions in 180,000 exact long-horizon steps and 12,000 exact suite steps).
- When the model omits a mechanism, the engine has no intrinsic way to know: it emits self-consistent but false predictions, labels them accepted, and in `verify` labels adversarial plans SAFE. The measured silent hallucination rate is 91–99.85% in the partial-model arms, with 0% detection recall.
- The correct architectural response is not a better transition engine; it is an explicit epistemic layer that distinguishes model-derived claims from externally observed ones, monitors observations, and propagates correction/quarantine.
