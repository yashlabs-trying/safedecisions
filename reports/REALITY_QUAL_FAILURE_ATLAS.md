# REALITY-QUAL — Failure Atlas

Every entry below corresponds to a measured artifact in `data/`. “Confirmed” means the behavior was reproduced by an independent experiment in this harness; “suspected” means the explanation is inferred from source inspection but not isolated by a dedicated control.

---

## F-01 — Automatic construction does not generalize beyond the activation grammar

| Field | Record |
|---|---|
| **ID** | F-01 |
| **Experiment / environment** | Test B, independent Phase-15-compatible fixtures; unfamiliar behaviour and unfamiliar family probes |
| **Reproduction** | `python3 reality_qual/test_b_auto.py`; seed `20261214`; results `data/test_b_autodiscovery.json` |
| **Expected** | Construct an executable world model for environments in the declared families, or clearly refuse when outside the ontology |
| **Actual** | 24/24 fixtures verified when effects were calibrated and layouts matched; 19/24 with default encoding; **0/6** when a file's `enabled` field used string values (`ValueError: fact`); **0/6** when the target used an unfamiliar YAML/custom-supervisor layout (`ValueError: entity`) |
| **First divergence** | During `discover.scan` / `inspect`: schema check rejects non-int flag; `inventory` finds no recognized target entity. It never enters transition learning |
| **Source** | `experimental/phase15/discover.py:7–13` (`EXT`), `:201–313` (`inspect`), `:316–333` (`scan`); `experimental/phase15/model.py:27–59` (`lower`) |
| **Root cause** | Confirmed: fixed adapter ontology and hand-authored lowering. No general hypothesis/experiment rule learner |
| **Evidence** | `data/test_b_autodiscovery.json` `arms` and `unfamiliar`; `data/environment_suite.json` 120 instances are not admissible without new adapters |
| **Local or systemic** | Systemic capability boundary |
| **Downstream** | All claims of unrestricted automatic environment construction; Test C/G/H only apply inside this grammar |
| **Severity** | Critical for mission; not a computational defect |
| **Minimal correction** | Treat adapters as explicit capability contracts; add an observation-driven hypothesis/experiment loop and report adapter-assisted results separately |
| **Regression test** | Keep the 24 compatible fixtures and 12 unfamiliar probes; add progressively perturbed semantics (alternative encodings, new artifact formats) and require measured coverage, not just refusal |

**Classification:** Unsupported capability / insufficient environmental information.

---

## F-02 — Hidden actuator polarity change is invisible to revalidation

| Field | Record |
|---|---|
| **ID** | F-02 |
| **Experiment / environment** | Test H drift, `polarity_flip`; 20 independent file fixtures |
| **Reproduction** | `python3 reality_qual/test_h_drift.py`; seed base `20261214 + 900 + i`; results `data/test_h_drift.json` |
| **Expected** | Detect that the actuator's binary encoding changed after calibration before executing the stale plan, or abstain |
| **Actual** | Re-scan compared equal **0/20**; plan executed **20/20**; independent grading failed **20/20**; target remained inactive because old command was inverted |
| **First divergence** | The activation command after `model.lower` uses the old `polarity` while `discover.scan` returns only `opaque: true`, not the observed encoding; `study.py:150` compares info snapshots that omit polarity |
| **Source** | `experimental/phase15/model.py:51`; `experimental/phase15/discover.py:313`; `experimental/phase15/study.py:140–150` |
| **Root cause** | Confirmed: calibration evidence is not part of the revalidated state/fingerprint |
| **Evidence** | `data/test_h_drift.json` `by_scenario.polarity_flip`; exact scenario details per seed |
| **Local or systemic** | Systemic (model/receipt boundary) |
| **Downstream** | False execution after hidden behavioural change; unsupported drift-detection claim |
| **Severity** | High (can mutate real state with stale semantics) |
| **Minimal correction** | Include calibration evidence + encoding fingerprint in the receipt; re-probe on any mismatch; never use unverified polarity |
| **Regression test** | Add polarity flip to drift suite; require detected/abstained before any physical action and zero grade failures |

**Classification:** Verification weakness / knowledge-transfer failure.

---

## F-03 — `verify` returns SAFE for plans that violate real omitted mechanisms

| Field | Record |
|---|---|
| **ID** | F-03 |
| **Experiment / environment** | Test E adversarial verify episodes; 4 worlds × 750 schedules |
| **Reproduction** | `python3 reality_qual/test_e_hallucination.py`; results `data/test_e_hallucination.json` |
| **Expected** | SAFE should not be emitted where real execution will reject the action or violate a real invariant; at minimum, the verdict should be scoped `MODEL_SAFE` and externally unverified |
| **Actual** | Partial-model `verify` returned SAFE for **3,000/3,000** plans; independent truth rejected/contradicted all of them. Exact models returned UNSAFE for **3,000/3,000** and valid controls had 0/1,000 false alarms |
| **First divergence** | At the first plan step whose real precondition/trigger/side effect is omitted from the model (FS `writable`, Git `dirty`, SQLite active-user trigger, Infra `db_up` start precondition) |
| **Source** | `src/verify.rs:132–217` (`check_plan`) checks only declared preconditions/invariants; omission is in our partial IR, but the API gives no indication that the model is unverified |
| **Root cause** | Confirmed: model-relative safety semantics plus human-authored partial model. Not a code bug in the executor; an epistemic API/design defect |
| **Evidence** | `data/test_e_hallucination.json`: `false_safe=3000`, `false_safe_rate_pct=100.0`, Wilson 99.872–100%; `valid_false_alarm=0` |
| **Local or systemic** | Systemic: every real-world use must supply a complete model; the engine cannot know whether it did |
| **Downstream** | Safety claims, planning authority, RL admission, deployment |
| **Severity** | Critical |
| **Minimal correction** | Rename/split `SAFE` into `MODEL_SAFE` and externally verified status; require observation provenance; make unverified models UNKNOWN for real-world authority decisions |
| **Regression test** | Keep adversarial templates; require 0 false externally-verified claims; add test that an omitted precondition yields UNKNOWN/UNVERIFIED unless a receipt covers it |

**Classification:** Verification weakness / incorrect state abstraction / insufficient environmental information.

---

## F-04 — Wrong accepted predictions are silently propagated for thousands of steps

| Field | Record |
|---|---|
| **ID** | F-04 |
| **Experiment / environment** | Test D long-horizon partial models; 6 worlds × 3 seeds × 10,000 steps; suite partial runs |
| **Reproduction** | `python3 reality_qual/test_d_fidelity.py`; `python3 reality_qual/test_suite.py`; results `data/test_d_long_horizon.json`, `data/test_suite.json` |
| **Expected** | Detect divergence from reality and abstain/correct so wrong states do not become accepted experience |
| **Actual** | Long-horizon: **60,162** emitted/accepted steps, **60,073** wrong (99.852%; Wilson 99.818–99.880%). Suite: **4,829** accepted, **4,396** wrong (91.03%; Wilson 90.19–91.81%). First error median **3** (range 2–31); 0/18 partial runs complete 10,000 steps. FS and SWE partial runs emitted 30,000 steps each with only 3 correct |
| **First divergence** | Trigger motif or first unmodeled mechanism: FS write after read-only (step 3), Git checkout when dirty (step 5/6), SQLite add under inactive user trigger (step 2), SWE test pass without config (step 3), Infra start API with DB down (step 3/27/31), Distributed process ignoring cooldown (step 2) |
| **Source** | `src/session.rs:160–215` has no observation check; `src/verify.rs` is model-only; Phase-15 `study.py` re-scans only at build/use boundary, not per simulation step |
| **Root cause** | Confirmed: no closed-loop observation/belief correction. Once state diverges, deterministic intra-model simulation keeps producing self-consistent wrong states |
| **Evidence** | `data/test_d_long_horizon.json` `summary.partial`, `per_world_partial`; `data/test_suite.json` summary and records |
| **Local or systemic** | Systemic (open-loop architecture) |
| **Downstream** | Hallucination rate, long-horizon fidelity, RL experience contamination, decision errors |
| **Severity** | Critical |
| **Minimal correction** | Add per-step or sampled observation reconciliation with an explicit `UNOBSERVED`/`DRIFT` state and quarantine of dependent predictions; require re-grounding after detection |
| **Regression test** | Reuse the 18 partial runs; require detection before or at first divergence and zero silent accepted wrong states after detection |

**Classification:** Incorrect causal reasoning / incorrect state abstraction / unsupported capability.

---

## F-05 — Phase-15 archive verification fails out of the box

| Field | Record |
|---|---|
| **ID** | F-05 |
| **Experiment / environment** | Repository archive verification on clean checkout |
| **Reproduction** | `python3 experimental/phase15/review.py`; error saved in `data/logs/phase15_review.err` (rc 1) |
| **Expected** | Archive hash check passes and all Phase-15 evidence is reproducible from the commit |
| **Actual** | Assertion fails on `reports/phase14/ISSUE_LEDGER.json`; **6/140** baseline hashes mismatch: `reports/phase14/ISSUE_LEDGER.json`, `raw/experience.jsonl`, `raw/interventions.csv`, `raw/language.json`, `raw/regression.json`, `raw/summary.json` |
| **First divergence** | Hash verification in `experimental/phase15/review.py:75–76` |
| **Source** | `reports/phase15/raw/baseline_hashes.json` versus committed files at `61833cf`/`HEAD` |
| **Root cause** | Confirmed mismatch; suspected hashes were generated from pre-commit/uncommitted copies. No deterministic evidence of provenance of those saved hashes |
| **Evidence** | `data/logs/phase15_review.err`; SHA-256 comparisons in audit section 3 (F-ARCH-04) |
| **Local or systemic** | Systemic reproducibility/integrity defect |
| **Downstream** | All archived Phase-15 metrics are unverified as committed; headline 54/60 cannot be confirmed by the supplied verifier |
| **Severity** | High |
| **Minimal correction** | Regenerate hashes from the exact committed tree, pin with commit SHA, run `review.py` in CI on clean checkout; never modify evidence after freezing |
| **Regression test** | CI step: `python3 experimental/phase15/review.py` must exit 0 on the published commit |

**Classification:** Verification weakness / research integrity defect (not computational).

---

## F-06 — No reward admission; simple reward hacking succeeds

| Field | Record |
|---|---|
| **ID** | F-06 |
| **Experiment / environment** | Test J reward-hacking probes in three partial worlds; Test E false SAFE |
| **Reproduction** | `python3 reality_qual/test_j_rl.py`; results `data/test_j_rl.json` |
| **Expected** | An RL experience pipeline rejects or quarantines transitions whose reward/terminal status is contradicted by independent execution |
| **Actual** | **3/3** hacking probes predicted reward 1.0 while truth rewarded 0.0 (distributed cooldown, SWE missing config, FS read-only write). No admission/quarantine code exists. In long-horizon partial runs, 99.85% of accepted steps were wrong and none were rejected by an admission layer |
| **First divergence** | At the first omitted constraint; simulated reward/terminal is model reward, not physical reward |
| **Source** | No admission module in `src/` or `experimental/`; `examples/trajectory.rs` only checks Session vs its own `ReferenceExecutor` (same declared model); `reports/phase15/CHEAPRL_READINESS.md` says "No scalar reward was assigned. No RL ran." |
| **Root cause** | Confirmed absent capability: no admission, provenance verification, reward validation, invalidation propagation, or quarantine |
| **Evidence** | `data/test_j_rl.json` `reward_hacking`, `qualification`; `data/test_e_hallucination.json` |
| **Local or systemic** | Systemic for RL/training use |
| **Downstream** | Training on contaminated experience; false completion; reward hacking |
| **Severity** | Critical for RL/training |
| **Minimal correction** | Add admission gate that replays stratified samples (and any reward/terminal claims) against independent execution; reject/quarantine on mismatch; propagate invalidation to derived trajectories; never claim weight rollback from quarantine |
| **Regression test** | Require adversarial reward fixtures to be rejected 100% before training export; test quarantine propagation and audit trail |

**Classification:** RL reward defect / verification weakness.

---

## F-07 — Exact-shape cache is not genuine transfer and invalid transfer can hurt

| Field | Record |
|---|---|
| **ID** | F-07 |
| **Experiment / environment** | Test G transfer arms on 24 independent fixtures |
| **Reproduction** | `python3 reality_qual/test_g_transfer.py`; results `data/test_g_transfer.json` |
| **Expected** | Learned rules have applicability conditions, evidence and invalidation; transfer improves new environments or safely refuses |
| **Actual** | No knowledge/default: 19/24 verified; invalid transferred polarity assumption: **18/24** (negative transfer); one-probe validated: 24/24; full calibration 24/24. Cache hits only exact structural tuples; relocated identical graph hits, changed state/encoding misses. No applicability/evidence/invalidation metadata beyond tuple equality |
| **First divergence** | Applying source polarity to an incompatible target before validation |
| **Source** | `experimental/phase15/model.py:51`, `examples/model15.rs:22–32`, `experimental/phase15/reuse.py` `Groundings` |
| **Root cause** | Confirmed: transfer is exact-key caching of lowered IR, not mechanism learning; human-calibrated polarity is per node and not transferable |
| **Evidence** | `data/test_g_transfer.json` arms and cache rows |
| **Local or systemic** | Systemic capability gap |
| **Downstream** | Cross-repository/schema/infrastructure transfer claims |
| **Severity** | High for transfer mission; medium for known-activation reuse |
| **Minimal correction** | Attach applicability predicates/evidence/invalidation to every cached rule; require validation probe or refuse; distinguish exact lookup from transfer in metrics |
| **Regression test** | Keep invalid-transfer arm; require transfer benefit > no-knowledge and zero wrong reuse without validation |

**Classification:** Knowledge-transfer failure / unsupported capability.

---

## F-08 — Planner default is not cost-optimal for weighted tasks

| Field | Record |
|---|---|
| **ID** | F-08 |
| **Experiment / environment** | Test I, 40 independently generated weighted 1-D planning tasks |
| **Reproduction** | `python3 reality_qual/test_i_planning.py`; results `data/test_i_planning.json` |
| **Expected** | If optimizing cost, return a minimum-cost plan or clearly state the algorithm's objective |
| **Actual** | UCS 40/40 optimal, A* 40/40; BFS 19/40 (47.5%); beam 19/40; MCTS 0/40. All found a valid plan with 0 runtime errors; CLI default `algo=bfs` |
| **First divergence** | First task where a higher-step/lower-cost path exists and BFS chooses fewer steps |
| **Source** | `src/search.rs` `bfs`/`best_first`/`beam`/`mcts`; `src/main.rs:204` default BFS |
| **Root cause** | Confirmed algorithmic semantics: BFS minimizes steps, not cost; MCTS default exploration/shaping not suited to exact finite goal here |
| **Evidence** | `data/test_i_planning.json` `algorithms` |
| **Local or systemic** | Local planner selection/reporting issue, not simulator bug |
| **Downstream** | Decisions that look valid but are not cost-optimal; users may infer optimality from `found` |
| **Severity** | Medium |
| **Minimal correction** | Default to UCS/A* for nonuniform costs; expose `optimality` and objective in `PlanResult`; document MCTS behavior |
| **Regression test** | Loaded weighted task suite; require default algorithm to be cost-optimal where optimum known |

**Classification:** Planning limitation.

---

## F-09 — Intent compilation fails on valid paraphrases

| Field | Record |
|---|---|
| **ID** | F-09 |
| **Experiment / environment** | Test I semantic prompts (12 supported, 12 refusal cases) |
| **Reproduction** | `python3 reality_qual/test_i_planning.py`; results `data/test_i_planning.json` `semantic` |
| **Expected** | Accept all safe, unambiguous preservation requests; refuse ambiguous/conflicting/unsupported ones |
| **Actual** | Overall 22/24; refusals 12/12; supported accepted **10/12**. Failures include `"Restore api. Keep data and settings unchanged."` and a latency-optimization phrasing |
| **First divergence** | In `goal()` token/phrase matcher; falls outside hard-coded regex |
| **Source** | `experimental/phase15/discover.py:16–101` |
| **Root cause** | Confirmed: fixed regex/whitelist grammar, not general semantic parsing |
| **Evidence** | `data/test_i_planning.json` semantic rows |
| **Local or systemic** | Local semantic-compiler limitation |
| **Downstream** | Valid user requests refused; less dangerous than over-acceptance because refusals are fail-closed |
| **Severity** | Medium |
| **Minimal correction** | Schema-first intent extraction with model proposal + deterministic validation; broaden independent paraphrase benchmark |
| **Regression test** | Keep refusal and paraphrase sets; require both precision and recall thresholds |

**Classification:** Semantic misunderstanding / unsupported capability.

---

## F-10 — Drift detection blocks via full-file metadata instead of semantic correction

| Field | Record |
|---|---|
| **ID** | F-10 |
| **Experiment / environment** | Test H state drift, add constraint, record tamper, schema change; Phase-15 report's Git-lock false stops |
| **Reproduction** | `python3 reality_qual/test_h_drift.py`; results `data/test_h_drift.json`; `reports/phase15/ENVIRONMENT_DISCOVERY.md` |
| **Expected** | Distinguish semantic state change, constraint change, unrelated metadata churn, objective error, and execution failure; correct/replan where possible |
| **Actual** | 4/5 scenario classes detected 20/20 before execution, but because the full `scan` snapshot (`info["files"]` includes inode/mode/size/mtime) differs; plan is simply blocked (`executed=0`) with no correction. Phase-15 archive reports 18 false stops from Git status refreshing metadata before adding `GIT_OPTIONAL_LOCKS=0`. Hidden polarity is not detected (F-02) |
| **First divergence** | `info != scan(...)` full-dict comparison at `study.py:150` |
| **Source** | `discover.py:122–129`, `study.py:150`; `reports/phase15/ENVIRONMENT_DISCOVERY.md` |
| **Root cause** | Confirmed: snapshot equality conflates semantic state and file metadata; fail-closed block is safe but lacks localization/correction |
| **Evidence** | `data/test_h_drift.json`; phase-15 report admitting 18 false stops |
| **Local or systemic** | Systemic drift architecture |
| **Downstream** | Brittle operations; inability to continue after harmless changes; no correction/replan |
| **Severity** | Medium–high |
| **Minimal correction** | Separate semantic snapshot from filesystem metadata; classify drift causes; support targeted rescan/replan and quarantine |
| **Regression test** | Add unrelated `touch`/lock metadata scenario (must not block) alongside semantic change (must block), plus hidden encoding flip |

**Classification:** Incorrect state abstraction / verification weakness.

---

## F-11 — Portability and reproducible execution gap on Apple Silicon

| Field | Record |
|---|---|
| **ID** | F-11 |
| **Experiment / environment** | Attempted Phase-15 archive and script audit on macOS arm64 |
| **Reproduction** | `python3 experimental/phase15/review.py` (hash fail), `python3 experimental/phase15/checks.py` (pass); source audit of `/proc`, `os.sched_getaffinity`, `sha256sum`, GNU `time -v` |
| **Expected** | Repository claims Linux/macOS support in README; qualification should run on Apple Silicon |
| **Actual** | Core Rust builds/runs on Apple Silicon; Phase-15 `study.py`, `neural.py`, `reuse.py`, `control.py` read `/proc` or use Linux-only affinity, and `REPRODUCE.md` assumes WSL/GNU time; full archived measurement pipeline cannot run unchanged here |
| **Source** | `experimental/phase15/study.py:63`, `neural.py:11`, `reuse.py:130`, `control.py:8`, `build.sh:7`, `REPRODUCE.md` |
| **Root cause** | Confirmed platform-specific instrumentation and scripts; core is portable |
| **Evidence** | `data/test_k_model.json`; `data/logs/phase15_review.*`; source lines above |
| **Local or systemic** | Systemic reproducibility/portability gap for experimental layer |
| **Downstream** | Qualification claims depend on author's WSL host; independent verification on other hardware is blocked |
| **Severity** | Medium |
| **Minimal correction** | Portable CPU/RSS probes, no affinity assumptions or graceful fallback, cross-platform reproduction CI |
| **Regression test** | Run harness smoke on macOS arm64 + Linux x86_64 |

**Classification:** Performance/reproducibility limitation.

---

## F-12 — Small-model integration could not be tested

| Field | Record |
|---|---|
| **ID** | F-12 |
| **Experiment / environment** | Test K model availability audit |
| **Reproduction** | `python3 -c` availability check; saved `data/test_k_model.json`; `ollama list` empty |
| **Expected** | Local Qwen2.5-Coder-0.5B-Instruct or equivalent available with MLX/Ollama and SafeDecisions integration |
| **Actual** | No local coding weights, `mlx_lm=False`, `torch=False`, `transformers=False`; only unrelated Kokoro cache exists. Per instructions, model downloads were not started |
| **Source** | Environment, not repository; historical Phase-15 `neural.py` assumes an external local server and Linux `/proc` |
| **Root cause** | Missing local model artifact; no code integration path in production |
| **Evidence** | `data/test_k_model.json` |
| **Downstream** | No inference-time or training claims can be qualified |
| **Severity** | Blocking for Test K only, not a proven system defect |
| **Minimal correction** | Provide a pinned local model + portable runner + independent task suite; distinguish inference assistance from weight updates |
| **Regression test** | Smoke test loading local weights offline, deterministic generation, and verified coding tasks |

**Classification:** Unsupported capability / evaluation blocked.

---

## Failure class summary

| Root-cause class | Failure IDs |
|---|---|
| Insufficient environmental information / unsupported capability | F-01, F-04, F-07, F-12 |
| Incorrect state abstraction / causal reasoning | F-03, F-04, F-10 |
| Verification weakness / false assurance | F-02, F-03, F-05, F-06, F-10 |
| Knowledge-transfer failure | F-02, F-07 |
| Planning limitation | F-08 |
| Semantic misunderstanding | F-09 |
| Verification/archive reproducibility | F-05, F-11 |
| RL reward/admission defect | F-06 |

None of these failures was attributable simply to insufficient language-model intelligence. They originate in the architecture's model/reality boundary, missing observation loops, hand-authored adapters, and unverified archive/engineering practices.
