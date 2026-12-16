# REALITY-QUAL — Master Report

**Evaluation date:** 2026-12-14 (local CPU, Apple M5, 16 GB unified memory)  
**System under test:** `yashlabs-trying/safedecisions` at `origin/codex/phase15-automatic-world-modeling` (`1da5337d85afa272182e8027dfb10b032b4d97ca`)  
**Baseline main:** `a90c012a32bf7778ef474e2d94261e03ef508f24` (clean clone; not the latest implementation)  
**Harness:** `reality_qual/` — independent Python reference worlds, OS/SQLite/subprocess adapters, and a separate Rust driver crate. No production source or simulation core file was modified.  
**Raw evidence:** `data/test_*.json`, `data/run_config.json`, `data/environment_suite.json`, `data/logs/`.

---

## Executive verdict

SafeDecisions is a **correct, fast, deterministic executor of a manually supplied finite model**. It is **not** a system that discovers arbitrary environment rules from observation, maintains fidelity to an undescribed real environment, detects its own semantic errors, transfers genuine mechanisms, or produces trustworthy RL experience without an external truth layer.

The strongest positive result is computational: **192,000 independently checked transitions** across typed arithmetic, simultaneous updates, aggregates, deep dependency chains, preconditions/permissions, rewards, and terminations produced **zero unexplained mismatches** (96,000 incremental + 96,000 reference), plus **3,638 branch/snapshot steps** with zero contamination. Separate **real OS/SQLite/Python-subprocess** checks produced **975/975** exact steps against independently observed truth.

The strongest negative result is epistemic: when a declared model omitted one real mechanism, SafeDecisions emitted and accepted **60,073 wrong states out of 60,162 accepted predictions (99.852%)** in long-horizon runs, and `verify` returned **SAFE for 3,000/3,000** adversarial plans whose real execution violated the omitted permission/dependency. The engine had **0% detection recall** because it has no observation-checking or belief-correction path in the tested API.

The Phase-15 automatic constructor is real but narrow. On 24 independently generated fixtures in its **human-defined activation grammar**, it scanned the correct closure, grounded a valid IR and found a physically verified minimum plan for **24/24 fixtures once hidden actuator encodings were calibrated** (`19/24` without calibration; one probe per opaque control was sufficient in this family). It scored **0/6** when the same file family used unfamiliar semantics and **0/6** on an unfamiliar family. The 120-instance frozen suite, which covers non-activation behaviour, is not admissible to the current automatic constructor without writing new adapters.

The committed Phase-15 archive is **not reproducible as committed**: its own `review.py` fails at the first integrity gate because **6 of 140** `baseline_hashes.json` hashes do not match the committed files. Therefore Phase-15's archived 54/60 headline is treated as **unverified archived evidence**, not as an independently reproduced result.

### Bottom line

**GO** for deterministic model execution and bounded planning on trusted, fully declared finite models.  
**NO GO** for automatic world construction outside the hand-built activation grammar, long-horizon real-world fidelity without observations, independent hallucination prevention, RL experience generation, neural training, or commercial deployment.

---

## Repository and execution record

| Item | Record |
|---|---|
| Primary commit | `1da5337d85afa272182e8027dfb10b032b4d97ca` (2026-12-14T18:54:16+05:30) |
| Primary branch | `origin/codex/phase15-automatic-world-modeling` |
| Isolation branch | `reality-qual/eval-phase15` in `/Users/harshvardhansinghshekhawat/reality-qual-20261214/safedecisions-eval` |
| Main baseline | `a90c012a32bf7778ef474e2d94261e03ef508f24`; clean working tree |
| Repository tests | `cargo test --release --locked`: **68 passed, 0 failed** |
| Harness build | Rust driver built separately; production `src/` untouched |
| Hardware | Apple M5, arm64, 16,384 MiB RAM, macOS 26.6.2 |
| Toolchain | rustc/cargo 1.100.1, Python 3.15.0 |
| Paid API / cloud GPU | None |
| Production changes | None |
| Suite manifest | Frozen in `data/environment_suite.json` (120 instances, seed 20261214) |

The `main` branch contains only the initial engine. The latest implemented work is on the Phase-15 branch, which includes prior Phase 10–15 libraries and reports. Evaluating `main` alone would have missed the automatic-construction and session work; evaluating only the Phase-15 reports would have accepted unverified claims. Both were inspected.

---

## How the evaluation was isolated

The harness separates:

1. **Independent ground-truth worlds** (`reality_qual/worlds.py`): six Python transition authorities for filesystem, Git-like repository, SQLite-style constraints, software/Python, infrastructure, and distributed workflow. They do not import SafeDecisions.
2. **Real adapters** (`reality_qual/test_real_envs.py`): actual temporary files and `chmod`, real SQLite with a trigger, and real Python subprocess tests.
3. **System under test**: the public Rust API via a separate `rq_driver` crate, the Phase-15 CLI binary, and the actual Phase-15 `discover.py`/`model.py` discovery code where automatic construction was evaluated.
4. **Independent grading**: physical readback, SQLite queries, filesystem metadata, subprocess exit status, or the Python world's own replay. No SafeDecisions transition was used as ground truth for fidelity.

The 120-instance suite has 40 development, 40 sealed, and 40 held-out instances across six families; the manifest was generated once and not tuned. Exact-model arms use **manually supplied Graph IR**, not automatic discovery. This distinction is essential: exact-arm fidelity measures the engine, not the intelligence of the model builder.

---

## Test results at a glance

| Test | What was measured | Result | Verdict |
|---|---|---|---|
| **A** Computational correctness | 192,000 independent differential transitions + 3,638 branch/snapshot steps + 975 real-environment steps | 0 mismatches, 0 snapshot contamination, 0 wrong accepted bounds/overflow in tests; all 68 repo tests pass | **PASS** |
| **B** Automatic construction | 24 independent Phase-15 compatible fixtures; 12 unfamiliar probes | 24/24 with calibrated effects; 19/24 default; 0/6 unfamiliar behaviour; 0/6 unfamiliar family; nodes/edges precision/recall 100% inside grammar | **PARTIAL** (narrow grammar only) |
| **C** Minimum data | 24 fixtures at probe budgets 0,1,5,10,20,50,100 | 79.2% verified at 0–1; 95.8% at 5; 100% at 10; effect accuracy 50% → 81.25% → 100% | **PARTIAL** |
| **D** Long-horizon fidelity | 6 worlds × 3 seeds × 10,000 steps, exact vs partial models | Exact: 18/18 complete, 180,000/180,000 steps; partial: 0/18 complete, first error median 3 (range 2–31), 99.85% wrong accepted | **PASS for declared model; FAIL for model-reality under omitted mechanisms** |
| **E** Hallucination | 3,000 adversarial verify episodes; 4,829 accepted suite partial steps; 60,162 accepted long partial steps | False SAFE 3,000/3,000 (100%); exact-model detection 3,000/3,000; valid false alarms 0/1,000; silent hallucination 91.03% suite / 99.85% long | **FAIL** |
| **F** Causal/counterfactual | 300 given-model counterfactual queries; causal discovery audit | Exact model 300/300; partial 269/300 (9 false accepts); automatic causal discovery absent | **FAIL for discovery; PASS only for given-model counterfactual execution** |
| **G** Transfer/adaptation | 24 fixtures under default/invalid/validated/oracle transfer; exact cache | No knowledge 19/24; invalid transfer 18/24 (negative); validated 24/24; oracle 24/24; only exact-shape cache hit | **FAIL for genuine transfer; PARTIAL for exact cache** |
| **H** Drift/self-correction | 5 drift scenarios × 20 | Re-scan caught 4/5 scenarios 100%; hidden polarity change 0/20 detected, 20/20 grade failures; no correction/rollback path | **PARTIAL / FAIL for hidden drift** |
| **I** Planning/decision | 40 weighted planning tasks; 24 semantic-compilation prompts | UCS/A* 40/40 optimal; BFS/beam 19/40; MCTS 0/40; semantic 22/24 (10/12 supported, 12/12 refusals) | **PASS for UCS/A* on declared models; PARTIAL overall** |
| **J** RL readiness | 12,000 exact simulated transitions; reward-hacking probes | 100% state/reward replay on valid schedules; 61.5% duplicate experiences; 0 terminal examples; 3/3 reward hacks; no admission/quarantine | **FAIL / NO GO** |
| **K** Small coding model | Local model availability audit | No local Qwen weights, no `mlx_lm`, no `torch`, no `transformers`, Ollama empty; not downloaded | **NOT TESTED / BLOCKED** |
| **L** Performance/economics | Release benchmarks, latency, RSS, real vs simulated FS/SQLite | 464k FS sim transitions/s vs 27.3 µs real FS op; 2.15 µs/transition; 0.69× at dense local 100-entity batch; CLI peak RSS 4.4 MiB | **PASS for speed; CONDITIONAL economics** |

---

## Research scorecard

Targets are qualification gate targets, not expected scores. A dimension is never averaged into a single misleading number.

| Dimension | Minimum target | Observed (independent evidence) | Verdict |
|---|---:|---|---|
| Computational correctness | 100% tested | 192,000/192,000 differential; 3,638/3,638 branch; 975/975 real short-horizon | **PASS** |
| Automatic world construction | 80% / 95% | 24/24 = 100% inside hand-built activation grammar after calibration; 19/24 = 79.2% default; 0/12 unfamiliar probes; 0/120 frozen suite admissible without new adapters | **PARTIAL** |
| Accepted transition accuracy | 95% / 99.9% | Exact supplied models: 100% (180,000/180,000). Partial supplied models: 99.85% wrong accepted long-horizon; 91.03% wrong accepted suite | **PASS only conditional on correct model; FAIL under model gaps** |
| Prediction coverage | 80% / 95% | Exact 100%; partial long-horizon 33.4% emitted; partial suite 40.2% emitted (engine rejects after divergence) | **PARTIAL** |
| Unseen-family accuracy | 70% / 90% | Manual exact models on held-out infrastructure/distributed: 100%; automatic constructor on unfamiliar family: 0/6 | **FAIL for automatic transfer; PASS only with manually supplied IR** |
| Counterfactual accuracy | 95% / 99.9% | Given exact model: 300/300; given partial model: 269/300 (89.7%); causal discovery absent | **PASS conditional; FAIL for autonomous mechanism identification** |
| Observation efficiency | 5× / 20× | 41 one-probe observations vs 123 three-probe observations on 24 fixtures (~3× fewer probes); no comparison establishing 5× end-to-end | **PARTIAL** |
| Knowledge-transfer efficiency | 2× / 10× | No end-to-end transfer speedup; exact cache relocation only; invalid transfer reduced success 19/24 → 18/24 | **FAIL** |
| Hallucination detection recall | 95% / 99.9% | 0% on emitted wrong predictions; no observation-checking monitor | **FAIL** |
| Silent hallucinations | <1% / <0.1% | 91.03% (suite partial) and 99.85% (long partial) of accepted predictions wrong | **FAIL** |
| Hidden drift detection | 90% / 99% | Re-scan 4/5 scenarios × 20 = 80/80 caught; hidden actuator polarity 0/20 caught | **PARTIAL** |
| Complete 100-step fidelity | 98% / 99.9% | Exact 18/18 complete; partial 0/18 | **PASS only with exact declared model** |
| Complete 1,000-step fidelity | 95% / 99% | Exact 18/18; partial 0/18 | **PASS only with exact declared model** |
| Complete 10,000-step fidelity | 90% / 99% | Exact 18/18 (180,000 steps); partial 0/18 | **PASS only with exact declared model** |
| Adversarial reward rejection | 95% / 100% | 0/3 reward-hacking fixtures rejected; no admission mechanism | **FAIL** |
| End-to-end cost reduction | 5× / 20× | 12.66× for FS simulation vs real ops ignoring model construction; not demonstrated end-to-end with discovery, human modeling, grading; dense batch 0.69× | **PARTIAL** |

---

## Answers to the 15 executive questions

1. **How accurate is the simulator compared with reality?**  
   With a manually correct model it matched reality exactly in every tested case: 180,000 long-horizon steps, 975 short real-environment steps, 192,000 differential steps. With an incomplete model it was wrong on 99.85% of accepted long-horizon predictions. Accuracy is therefore conditional on model correctness, not an intrinsic property of the engine.

2. **How long can it simulate without meaningful divergence?**  
   With an exact declared model: beyond 10,000 tested transitions in all six lightweight worlds (no observed divergence; censored at 10,000). With one omitted mechanism: first divergence median **3 transitions** (range 2–31); 0/18 partial runs completed 10,000 steps. There is no automatic repair, so open-loop error is permanent until externally corrected.

3. **What is its actual hallucination rate?**  
   On emitted predictions from partial models: **91.03%** wrong in the 120-instance suite (4,396/4,829 accepted; 95% Wilson 90.19–91.81%) and **99.852%** wrong in long-horizon runs (60,073/60,162; 99.818–99.880%). On adversarial `verify` plans, **3,000/3,000** were labelled SAFE while real execution contradicted the model. Exact models produced zero wrong predictions in the tested valid schedules.

4. **What percentage of hallucinations escape detection?**  
   **100%** of emitted wrong predictions in these experiments. There is no observation monitor or per-step truth check in the public execution path. Detection only occurs if an external grader/readback fails, or if a fresh full re-scan happens to change the structural snapshot.

5. **How much data does it require to construct a new environment?**  
   For the narrow Phase-15 activation grammar: structural scan + **3 probes per opaque control** by the shipped `refine`; 24/24 verified at a budget of 10 total probes across 24 fixtures (48 used, because budget was rounded to 3-probe units). One probe per opaque control was sufficient in this noiseless family and gave 24/24. Without probes: 19/24. For arbitrary software behaviour, no construction procedure exists.

6. **Can it discover unknown rules automatically?**  
   No. It can read a fixed set of declared artifact schemas and lower them to a monotone activation IR. It does not infer arbitrary transition rules, precondition logic, rewards, hidden side effects, or causal mechanisms. Unfamiliar semantics and families fail closed (0/6 each) rather than being learned.

7. **Can it transfer intelligence between environments?**  
   No genuine mechanism transfer was demonstrated. It can reuse an exact structural cache entry after relocation (same graph shape); changed state or encoding misses. Invalid transferred actuator polarity reduced success from 19/24 to 18/24. There are no applicability conditions, evidence vectors, or invalidation conditions beyond exact-key comparison.

8. **Can it detect hidden changes in behaviour?**  
   Partially. A full byte/metadata re-scan caught state drift, added constraints, record tampering, and schema changes before execution in 80/80 cases. It did **not** detect a hidden actuator polarity change: 0/20 detected, 20/20 executed and failed physical grading. It blocks rather than repairs; there is no correction or rollback.

9. **Does it produce reliable reinforcement learning experiences?**  
   Not as an independently qualified RL source. On truth-valid exact-model schedules it can emit 12,000 transitions whose state/reward match independent replay 100%, but there is no admission/quarantine, no reward validation against reality, no terminal diversity in the tested corpus (0 terminal transitions), 61.5% duplicate experience tuples, and 3/3 simple reward-hacking probes succeeded. The cheapRL integration is a report-level interface note, not implemented code.

10. **Does it genuinely reduce total computation?**  
    For repeated simulation of an already-built model, yes at the transition level: 464k FS transitions/s vs 27.3 µs per real FS operation, about 12.7× cheaper per step; global/aggregate workloads are only ~2.7× faster than reference and dense local batch 100 was 0.69× (slower than reference). End-to-end cost reduction is not established because discovery, model construction, independent grading, and human modeling dominate. A 122-second bridge build would need about 94 sweeps in Phase-15's own accounting; our measurements likewise do not amortize a one-off model in a single sweep.

11. **Five biggest scientific limitations:**  
    (1) Model acceptance is conflated with truth: SAFE is relative only to declared invariants. (2) No closed-loop observation, belief correction, or per-step hallucination detector. (3) No general rule induction or causal identification; adapters encode the ontology. (4) No valid mechanism-level transfer, only exact cache lookup. (5) Long-horizon claims are conditional on a hand-correct model; no real-system 10k-step fidelity was shown.

12. **Five biggest engineering limitations:**  
    (1) Phase-15 archive integrity fails (6/140 baseline hashes mismatched; review exits 1). (2) Reproduction is Linux/WSL-specific (`/proc`, `sched_getaffinity`, GNU time, `sha256sum`). (3) No RL admission, reward validation, or quarantine; no Gym/Python production binding. (4) Verification has no environment/receipt/timestamp/guard binding in the core path; drift/receipts are optional Python. (5) Scaling/soak guarantees are limited; hidden actuator encoding is outside the scanned snapshot.

13. **Architectural decisions preventing progress:**  
    - Separating "model" from "reality" only in documentation, not in API types: `SAFE` does not carry an observation provenance or verification receipt.  
    - Treating discovery as a fixed-schema scanner plus lowering into a monotone activation IR, rather than an observation-driven hypothesis/experiment loop.  
    - Putting calibration evidence outside the revalidation snapshot (`opaque` is recorded, polarity is not), so hidden behavioural drift is invisible.  
    - Optimizing the deterministic inner loop while leaving model construction, truth checking, and experience admission outside the architecture.  
    - Relying on exact input-key caches and manually authored IR for "transfer."

14. **What should we build next?**  
    In order: (a) an explicit epistemic verdict model (`MODEL_SAFE` vs externally verified) with receipts tied to observed state; (b) an observation/belief reconciliation loop with drift and actuator-encoding fingerprints; (c) a general observation-driven hypothesis/experiment constructor with adapter contracts and active learning; (d) an experience admission/filter layer that replays a stratified sample against physical or independent execution and quarantines contaminated trajectories; (e) then applicability-conditioned transfer and a real small-model integration.

15. **Are we ready to use this system for actual model training?**  
    **No.** Only an explicitly declared, independently validated model can be trusted for simulations; no admission/quarantine exists for generated experiences; no RL binding exists; no local model integration test was possible. Training on current automatic-construction outputs would contaminate on the first omitted mechanism.

---

## Separate GO / CONDITIONAL GO / NO GO verdicts

| Application | Verdict | Boundary |
|---|---|---|
| Deterministic simulation | **GO** | Declared finite models; 0 mismatches in 192k differential and 180k exact-world steps; known unsupported semantics (stochastic, multi-axis, concurrency) |
| Automatic environment construction | **CONDITIONAL GO** | Only within the human-designed activation grammar and adapter conventions; 24/24 calibrated independent fixtures, but 0/12 unfamiliar probes and 0/120 general suite coverage without new adapters |
| Long-horizon simulation | **NO GO** as a reality claim; **CONDITIONAL GO** for exact models | Exact declared model 18/18 complete at 10k; partial model 0/18, first error median 3; no closed-loop correction |
| Unseen-environment generalization | **NO GO** | 0/6 unfamiliar behaviour, 0/6 unfamiliar family; held-out exact arms depend on manually written IR |
| Autonomous decision-making | **NO GO** | Planner is correct on declared models (UCS/A* 40/40) but inherits model errors; 3,000/3,000 false SAFE verify plans under partial models |
| RL experience generation | **NO GO** | No admission/quarantine, reward hacking succeeds, 0 terminal examples, no RL binding |
| Neural model training | **NO GO** | Not implemented; cheapRL interface doc only; Qwen integration blocked/untested |
| Commercial deployment | **NO GO** | Epistemic, archive-integrity, portability, drift and RL safety gaps listed above |

---

## Evidence map

- **A:** `data/test_a_correctness.json`, `data/test_a_branch.json`, `data/test_real_envs.json`, `data/logs/cargo_test.log`
- **B/C/G:** `data/test_b_autodiscovery.json`, `data/test_c_data.json`, `data/test_g_transfer.json`
- **D/Real:** `data/test_d_long_horizon.json`, `data/test_real_envs.json`, `data/test_suite.json`, `data/environment_suite.json`
- **E/F:** `data/test_e_hallucination.json`, `data/test_f_counterfactual.json`
- **H:** `data/test_h_drift.json`
- **I:** `data/test_i_planning.json`
- **J/K:** `data/test_j_rl.json`, `data/test_k_model.json`
- **L:** `data/test_l_performance.json`
- **Archive failure:** `data/logs/phase15_review.err`, `data/logs/phase15_review.rc`, `reports/phase15/raw/baseline_hashes.json`
- **Hardware/config:** `data/run_config.json`

## Reproduction

From the repository root after building:

```bash
export PATH="$HOME/.cargo/bin:$PATH"
cargo test --release --locked
cargo build --release --locked --example model15
cargo build --release --manifest-path reality_qual/rust_driver/Cargo.toml
for f in test_a_correctness.py test_a_branch.py test_b_auto.py test_c_data.py \
         test_d_fidelity.py test_real_envs.py test_suite.py test_e_hallucination.py \
         test_f_counterfactual.py test_g_transfer.py test_h_drift.py test_i_planning.py \
         test_j_rl.py test_l_performance.py; do
  python3 "reality_qual/$f"
done
```

`test_c_data.py` and `test_b_auto.py` use the built `target/p15/model15` copied from the `model15` example. The archive verifier command is `python3 experimental/phase15/review.py`; it currently exits 1 (see audit).

## Final qualification statement

The current SafeDecisions system is a good **symbolic execution substrate** and a narrow, carefully bounded **automatic grounding prototype**. It is not yet a reality simulator in the sense of the mission. Its central defect is not the execution engine; it is that the engine has no way to tell whether its declared model matches reality, and the surrounding architecture has no general mechanism to discover, monitor, correct, transfer, or qualify that model. The roadmap in `REALITY_QUAL_RESEARCH_ROADMAP.md` addresses those measured gaps in priority order.
