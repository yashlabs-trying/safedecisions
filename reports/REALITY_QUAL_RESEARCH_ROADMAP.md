# REALITY-QUAL — Research Roadmap

This roadmap is derived only from failures measured in this qualification. Each item names the evidence and an acceptance test. It is ordered by scientific risk, not by ease of implementation.

---

## P0 — Must fix before any real-world authority or training claim

### 1. Separate model truth from environmental truth (epistemic typing)

**Evidence:** Test E: 3,000/3,000 partial-model plans returned SAFE while truth contradicted them; Test D: 99.852% wrong accepted long-horizon predictions; `src/verify.rs:132–217`.

**Build:**
- Replace/qualify `SAFE` with explicit values such as `MODEL_SAFE`, `EXTERNALLY_VERIFIED`, `STALE`, `UNOBSERVED`, and carry a structured `Evidence` object: model hash, observation receipt/version, scope, horizon, timestamp, authority.
- Any external action or training admission requires externally verified evidence when the claim concerns reality; otherwise return `UNKNOWN`/abstain.
- Store per-query coverage/provenance rather than a single program-global `unmodeled` flag.

**Acceptance tests:**
- On the 3,000 adversarial partial-model templates, `EXTERNALLY_VERIFIED` false claims = 0 (currently 3,000).
- A model with an omitted FS `writable` precondition returns `UNKNOWN/UNOBSERVED`, not `SAFE`.
- Exact-model valid controls keep 0/1,000 false alarms.

### 2. Closed-loop observation, drift localization and correction

**Evidence:** Test D first divergence median 3 (range 2–31), 60,073/60,162 wrong accepted; Test H hidden polarity 0/20 detected, 20/20 grade failures; structural drift blocks rather than repairs (80/80 detected, 0 corrections).

**Build:**
- Observation interface independent of the simulator: `observe(scope) -> typed facts + version/fingerprint + receipt`.
- Differential monitor at chosen checkpoints: compare predicted vs observed; classify mismatch as state drift, rule/constraint change, actuator-encoding change, objective error, execution failure, or computational defect.
- Belief-correction transaction: update initial state/rules with evidence; invalidate dependent predictions; quarantine affected branches; replan.
- Store calibration evidence/polarity fingerprints in the revalidated object. Re-probe on mismatch or repeated action failure.
- Rollback is only possible for model branches, not physical effects; make that boundary explicit.

**Acceptance tests:**
- Test H polarity flip detection 20/20 before any wrong physical action (currently 0/20); zero grade failures after detection.
- On partial long-horizon triggers, first wrong accepted state after detection = 0; correction latency and real observations reported per event.
- Re-run 10,000-step closed-loop arm; report raw and accepted trajectory accuracy separately.

### 3. General observation-driven environment construction

**Evidence:** Test B: 0/6 unfamiliar behaviour, 0/6 unfamiliar family, 0/12 total; 0/120 frozen suite admissible without new adapters; Test C shows success is driven by a two-candidate prior and human-coded ontology.

**Build:**
- Keep the safe bounded scanner as an adapter, but introduce a general hypothesis/experiment loop: candidate state variables, preconditions, effects, dependencies and delayed effects; active experiments that distinguish competing hypotheses; explicit UNKNOWN when evidence cannot identify a mechanism (Test F).
- Adapter contract with declared capabilities, coverage and provenance; report adapter-assisted results separately from unrestricted discovery.
- Use the frozen 120-instance suite as a target; start with real filesystem/SQLite/Python/Git adapters and add held-out infrastructure/distributed adapters incrementally.
- Add an independent causal-identification test with correlation/common-cause/direct-cause alternatives; require UNKNOWN where observational data are insufficient.

**Acceptance tests:**
- Construction accuracy on sealed unseen instances of the 120 suite (current 0/120 admissible) with a stated minimum; no tuning on sealed cases.
- Unfamiliar-family and unfamiliar-behavior probes measured separately; refusal allowed but must be reported as refusal, not success.
- Rule precision/recall, hallucinated rule rate, and observation count logged per environment.

### 4. Experience admission, reward validation and quarantine

**Evidence:** Test J: 3/3 reward hacks succeeded; 0/3 rejected; 0 terminal examples; 61.5% duplicates; Test E partial acceptance 99.85% wrong long-horizon.

**Build:**
- Admission gate before experience export/training: independently replay a stratified sample (and all reward/terminal claims) against real execution or an independent executable; reject/quarantine on mismatch.
- Experience provenance DAG with invalidation propagation to derived trajectories; explicit distinction between quarantining data and rolling back model weights.
- Terminal/reset semantics tied to the environment, not just the declared model; add reward-hacking/extreme-action fixtures.
- Only then build a bounded Java/Python/Rust RL environment adapter; do not claim improvement until trained policies are evaluated without simulator assistance.

**Acceptance tests:**
- Adversarial reward/terminal fixtures rejection ≥95% (target 100% tested cases; currently 0%).
- Contaminated experience admission rate <1% (target <0.1%); independent replay of exported corpus passes.
- Terminal diversity and task-difficulty coverage reported; tests that quarantine does not falsely claim weight rollback.

---

## P1 — Required for credible generalization and safe operators

### 5. Applicability-conditioned knowledge transfer

**Evidence:** Test G invalid transfer 18/24 vs no-knowledge 19/24; only exact-tuple cache hits; Test H stale polarity not detected.

**Build:**
- Every cached/transferred rule carries applicability predicates, supporting evidence, dependencies and invalidation conditions (the mission's requested structure is currently absent).
- Distinguish exact lookup from mechanism transfer; require validation probes or refuse when applicability is unknown.
- Build a transfer benchmark across changed graph structures and domains with no-knowledge, transferred, validated, and invalid arms.

**Acceptance test:** Transfered arm strictly improves verified task success over no-knowledge on sealed new environments, with zero wrong reuse without validation; invalid arm is detected/quarantined rather than executed.

### 6. Planner objective alignment and policy validation

**Evidence:** Test I: BFS/beam 19/40 optimal, MCTS 0/40, UCS/A* 40/40; CLI defaults to BFS; Test B default 5/24 model plans failed physical grading.

**Build:**
- Default cost-aware search (UCS/A*) when action costs vary; return an explicit optimality/completeness field with algorithm caveats.
- Use `verify` plus an external postcondition/goal check and receipt before executing any policy plan; re-check after drift.
- Distinguish planner failure from simulation failure in reports: evaluate exact simulator + weak planner vs wrong simulator + optimal planner separately.

**Acceptance test:** On the 40-task weighted suite, default planner optimality 40/40; on adversarial partial-model plans, externally unverified plans never execute as SAFE.

### 7. Intent/semantic compiler robustness

**Evidence:** Test I semantic 10/12 supported accepted, 12/12 refusals; regex template in `discover.py:16–101`.

**Build:**
- Schema-first intent extraction with a model-assisted proposal and deterministic validator; keep fail-closed behavior for ambiguity/conflict.
- Add an independently authored paraphrase and adversarial prompt suite; measure entity/resolution accuracy, preservation clauses, ambiguity refusal, and prompt injection resistance.
- Do not let prompt text or discovered file contents add capabilities.

**Acceptance test:** ≥95% on supported independent paraphrases with 100% correct refusal on the conflict/ambiguity set, or explicitly report lower recall as a limitation.

### 8. Reproducibility, archive integrity and portability

**Evidence:** F-05: `review.py` fails 6/140 baseline hashes; F-11: `/proc`, affinity, GNU time, `sha256sum` make Phase-15 scripts Linux/WSL-specific; our macOS run only ran checks/review partially.

**Build:**
- Regenerate `baseline_hashes.json` from the exact committed tree; pin with commit SHA; run `python3 experimental/phase15/review.py` in CI on clean macOS arm64 and Linux x86_64.
- Replace Linux-only process/affinity/timing probes with portable implementations and graceful fallbacks.
- Store raw traces, seeds, commands, hardware, and binary SHA-256 with each report; never mutate frozen evidence after hash freeze.

**Acceptance test:** CI verifier exits 0 on a clean clone for both platforms; re-running a sealed study reproduces reported aggregate metrics within stated tolerances.

---

## P2 — Scaling and longer-term capability

### 9. Bounded continuous operation and resource supervision

**Evidence:** Phase-15 report admits "hard aggregate process control unresolved"; our evaluation did not run an extended soak; CLI benchmark peak RSS ~4.4 MiB only for small run; Python discovery spawns many subprocesses/DB connections.

**Build:** aggregate CPU/RSS/wall limits around adapters and discovery; cancellation propagation; long-running cache/memory tests (e.g. 8–12 hour soak) with leak detection; explicit budget accounting for physical operations and observations.

**Acceptance test:** Sustained 5,000–1,000,000 requests remain within declared memory/CPU bounds and cancellation latency; no unbounded cache growth.

### 10. Model expressiveness for real domains

**Evidence:** IR limits (one entity axis, finite deterministic state, no stochastic/continuous/concurrency); real adapters limited to narrow declared patterns; held-out infrastructure/distributed we modeled only as independent executables.

**Build:** Add multi-axis relational variables or a principled encoding, stochastic transitions if required by target domains, concurrency/transaction semantics, and richer temporal/delayed rules. Expand real adapters only after P0-P1 epistemic safeguards.

**Acceptance test:** Independent held-out domain instances (e.g. real queue with workers/retries, real multi-service process topology, real schema migration) reproduce observations with declared coverage and truthful UNKNOWN outside it.

### 11. Small coding-model integration and learning-efficiency study

**Evidence:** Test K blocked: no local weights/runner; archived Phase-15 model claims unverified.

**Build:** Provision a pinned local small coding model + portable runner; run 24–40 independently graded tasks across the six categories; compare A (no tool), B (execution feedback), C (SafeDecisions assistance), D (SafeDecisions + admission-qualified experience) with fixed budgets; then a tiny separate-corpus weight-update smoke test.

**Acceptance test:** Report verified coding accuracy, tool hallucinations, tokens, calls, wall time, and total computation; distinguish inference assistance from learning. Do not claim a 5× learning-efficiency gain without a powered independent evaluation.

---

## Ordered build sequence (next 90 days)

1. **Week 1–2:** epistemic verdict/evidence typing + archive CI fix + portable manifest (P0.1, P1.8).
2. **Week 3–5:** observation/receipt layer, drift classification, calibration fingerprint, closed-loop correction harness (P0.2).
3. **Week 6–8:** general observation-driven constructor on the frozen six-family suite with independent causal tests (P0.3, P1.7).
4. **Week 9–10:** experience admission/quarantine + reward-hack test suite + RL adapter smoke (P0.4).
5. **Week 11–12:** applicability-conditioned transfer, planner defaults/validation, published held-out rerun and updated scorecard (P1.5, P1.6).

Do not begin model-weight training until P0.1, P0.2 and P0.4 pass their acceptance tests on a clean, independently replayed sealed run.
