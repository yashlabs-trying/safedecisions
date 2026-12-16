# REALITY-QUAL — Architecture Audit

**Audited revision:** `1da5337d85afa272182e8027dfb10b032b4d97ca` (`origin/codex/phase15-automatic-world-modeling`)  
**Baseline inspected:** `a90c012` (`main`)  
**Method:** source inspection, `rg`/line-level reading, `cargo test --release --locked`, independent harness runs, and attempted archive verification. This audit describes source code, not prior phase claims.

---

## 1. Actual system boundaries

The repository contains **two different systems that are frequently conflated**:

1. **Production core (`src/`, `examples/`):** a Rust Graph-IR compiler, deterministic executor, copy-on-write state, bounded planners, verifier and an in-process session API. It has no SQLite, Git, filesystem, network, Python, or LLM dependency. It does not read an environment.
2. **Experimental Phase 10–15 qualification code (`experimental/phase12..phase15/`, selected `scripts/`):** Python fixture generators, hand-coded environment adapters, a fixed-schema scanner, an intent regex parser, and research drivers. These are not linked into the Rust library or the main CLI. The Phase-15 automatic constructor is entirely in this layer.

The README describes the first system and reports some of the second; the honest-limitations section admits several gaps, but its repository layout still says `tests/ 36 tests` although `cargo test` now reports **68 passed** and the test files are 14.

### Component map

| Component | Actual source | What is actually implemented | Status / boundary |
|---|---|---|---|
| **Environment discovery (general)** | `experimental/phase15/discover.py` | `inventory`, `scan`, `inspect`, fixed `EXT` map at lines 7–13; follows declared references from a target; caps 96 files / 12 nodes / 32 KiB file / 1 MiB DB | **Narrow, read-only scanner**, not general discovery. Requires adapter-compatible layouts. |
| **Semantic compiler (natural language)** | `experimental/phase15/discover.py:16` `goal`; `experimental/phase14/semantic.py` | Whitelist verb list, exact phrase stripping, one entity token, two-clause preservation regex | **Partial.** 10/12 supported prompts and 12/12 refusals in our independent 24-prompt test. No general intent compiler in core. |
| **Graph IR** | `src/ir.rs` | Typed, finite variables; one entity axis per variable; state/derived kinds; bounds; provenance/unmodeled flags; `deny_unknown_fields`; version 1 | **Implemented**. No multi-axis relational fluents, stochastic variables, continuous dynamics, or dynamic indexing. |
| **Expression language / type checking / compilation** | `src/expr.rs`, `src/compile.rs` | Parsing, type checking, checked integer arithmetic, rule topological sort, finite action grounding, bounds, duplicate-write rejection, dependency statistics, aggregate compilation | **Implemented**; 192k independent transitions matched. Hard caps and supported subset documented. |
| **Incremental execution** | `src/exec.rs` | Full reference executor; incremental dirty-slot/rule execution; integer sum/count delta maintenance; adaptive dense fallback; invariant scopes in `Session` | **Implemented**. Real/min/max global aggregates remain O(n). No concurrency. |
| **State representation / hashing / branching** | `src/state.rs` | Chunked `Arc` copy-on-write state; O(1) fork; incremental XOR hash; exact `same`; branch API | **Implemented**. Hash is non-cryptographic and explicitly not an identity proof. Branch memory sharing real (repo tests). |
| **Actions / transitions** | `src/exec.rs`, `src/compile.rs` | Simultaneous effects evaluated on pre-state; permissions and preconditions; rule recomputation; reward/termination/invariant diagnostics; bounds and overflow checks | **Implemented** with explicit semantics in `reports/TRANSITION_SEMANTICS.md`. Action rejection is an error, not a no-op. |
| **Dependency propagation** | `src/compile.rs` (topological levels/deps), `src/exec.rs` (`Scratch`, `triggered`, `Scope`) | Whole-variable and bound-slot dependency tracking; incremental aggregate paths | **Implemented**. Cycles rejected except self-reference. |
| **Snapshots / rollback** | `src/state.rs`, `src/session.rs` | `State::fork`, `Session::fork`, `reset` to initial; no physical rollback | **Implemented in-model**. No ability to undo real-world mutations. |
| **Planning** | `src/search.rs`, `src/assign.rs` | BFS, UCS, A*, beam, MCTS; bounded budget; unsafe-successor pruning; goal expression; assign/unit-matching path | **Implemented**; on 40 independent weighted tasks UCS/A* 40/40 optimal, BFS/beam 19/40, MCTS 0/40. Planner operates only on the declared model. |
| **Verification** | `src/verify.rs` | `check_action`, `check_plan`, lookahead, reachability, compare; SAFE/UNSAFE/UNKNOWN; counterexample traces; unmodeled/budget => UNKNOWN | **Implemented relative to declared invariants**. `check_plan` (`src/verify.rs:132–217`) never consults an environment, receipt, clock, or goal; a model with no invariant on a real failure can return SAFE. |
| **Deterministic delegation / session** | `src/session.rs` | `Session::new/reset/fork/available/verify/step`; shared budget, branch limit 256, deadline/cancel; replay cache; `Prediction` scope string | **Implemented in-process**. No environment observation, belief update, reset of external state, Gym/RL binding, or persistent cache. |
| **Real-world adapters** | `scripts/git_world.py`, `scripts/sqlite_world.py`, Phase-15 `lab.py`/`world.py` | Declared narrow Git/SQLite/file/Python/service patterns and test harness | **Experimental Python, not production**. README explicitly limits support and says guards/drift are optional Python with races. |
| **Drift / receipts / guards** | `scripts/receipts.py`, `scripts/freshness.py`, `scripts/drift_qualification.py`, Phase-15 `study.py:150` | Optional Python re-read/re-scan and metadata comparison; Phase-15 blocks on `info != scan(...)` | **Partial / not integrated**. Full re-scan detects some changes and blocks; does not represent hidden actuator encoding; no automatic correction/invalidation/quarantine. |
| **Belief correction** | No core implementation | None. Session state is model state only. | **Absent**. |
| **Rule discovery / causal learning** | Phase-15 `discover.py` + `model.py` only | Discovers existence/guards/edges for monotone activation, calibrates one binary control polarity via three probes | **Narrow, manual-ontology only**. No arbitrary rule induction; no causal identification. |
| **Knowledge transfer** | `experimental/phase15/model.py` `Native`, `examples/model15.rs`, `experimental/phase15/reuse.py` | Exact serialized-IR cache (16 entries); supplemental exact-tuple grounding cache | **Exact lookup only**. No applicability conditions/evidence/invalidation beyond key equality. |
| **Experience generation / cheapRL** | `src/session.rs` primitives; `examples/trajectory.rs`; `reports/phase10/CHEAPRL_INTERFACE.md` | In-process reset/fork/step/verify and one-shot trusted batch bridge | **No RL integration**. No Gym, no Python RL package, no reward admission, no quarantine. The cheapRL document is an architecture note, not code. |
| **LLM integration** | `experimental/phase15/neural.py`, `experimental/phase13/agent13.py`, Phase-14/15 studies | Optional external local server calls; deterministic grammars/choices; Qwen-era archived experiments | **Experimental, environment-dependent, not production**. Current checkout has no local model weights; `neural.py` reads `/proc`, so not portable as written. |
| **Benchmarks / generated tasks** | `src/bench.rs`, `src/taskgen.rs`, `tasks/` | In-memory synthetic scaling benchmarks and 100 parameterized structural tasks | **Implemented as synthetic structural tests**, not independent industrial environments. |

---

## 2. Production core observations (positive)

- The Rust core compiled and passed **68 tests** with `--release --locked`; the test suite includes the repository's own 100k differential test and COW/search/verification hardening tests.
- Our independent differential harness (different generator and Python reference, not the repo's `ReferenceExecutor`) compared both `IncrementalExecutor` and `ReferenceExecutor` against the Python reference for **192,000 transitions**, with zero state/reward/termination/invariant mismatches.
- Branch tests (80 cases, 3,638 prefix/branch steps) showed no parent mutation, no hash-chain break, and deterministic equal-state hashes.
- Real short-horizon tests against actual filesystem permissions, SQLite with a trigger, and Python subprocesses matched exact manually supplied IR for **975/975 steps** (FS 450, SQLite 450, Python 75). This demonstrates the executor is not merely self-consistent; when the model is right it tracks those real mechanisms.
- Edge tests behaved explicitly: checked integer overflow (`9223372036854775800 + 10`), division by zero, bound overshoot, derived-variable write rejection, and unknown action lookup all failed closed with typed errors.
- `verify` correctly turned action rejections into UNSAFE and budget/unmodeled cases into UNKNOWN in the workflows exercised; exact-model `check_plan` detected all 3,000 adversarial motifs.

These results support the **GO for deterministic simulation of trusted models**.

---

## 3. Code-level and architectural findings

### F-ARCH-01 — SAFE is model-relative, not reality-relative (critical)

**Location:** `src/verify.rs:132–217` (`check_plan`), `src/verify.rs:104–106` (`is_unmodeled`), `src/session.rs:201–204` (`Prediction.scope`).  
**Observed:** `check_plan` simulates the supplied `Program`; it marks SAFE when all declared invariants hold on every modeled step. It does not check physical truth, goal completion, observation age, or model provenance. In our adversarial set, partial models returned SAFE for **3,000/3,000** plans that truth rejected or contradicted.  
**Why it matters:** The API name and report language invite readers to interpret SAFE as a statement about the environment. The README does warn that SAFE is relative to the declared model, but the type and value carry no machine-readable epistemic boundary beyond a free-text `scope`.  
**Minimal correction:** Introduce distinct verdicts or fields (`MODEL_SAFE`, `EXTERNALLY_VERIFIED`, `STALE`, `UNOBSERVED`), require an observation receipt/version for external claims, and treat an unverified model as UNKNOWN for any real-world authority decision. Add regression tests with a deliberately omitted precondition like FS write-after-`chmod_ro`.

### F-ARCH-02 — Discovery is a fixed-schema scanner, not a learner (critical for mission)

**Location:** `experimental/phase15/discover.py:7–13` (`EXT`), `:122–150` (`inventory`), `:201–313` (`inspect`), `:316–333` (`scan`); `experimental/phase15/model.py:27–59` (`lower`).  
**Observed:** It recognizes `.py`, `.service`, `.json`, `.unit`, `.release`, `data.db`, and a specific SQLite `enabled` column pattern. It follows declared `include`/`import`/FK/`wants` references and only emits a monotone 0/1 activation IR with unit-cost actions. Our 24 independent compatible fixtures achieved 100% calibrated verified success and 100% precision/recall on the declared closure. Our 6 behavior-changed fixtures (`enabled` as string) failed with `ValueError: fact` and our 6 unfamiliar-family fixtures failed with `ValueError: entity`; both scored **0/6**.  
**Assumption that causes incorrect outcomes:** Any environment outside the hand-coded ontology is either rejected or forced into the activation template. Refusal is safe here, but the system is not doing unrestricted construction.  
**Minimal correction:** Expose adapter contracts with explicit capabilities, coverage and provenance; add compositional rule induction with hypothesis testing before lowering; report "adapter-assisted" separately in every metric.

### F-ARCH-03 — Hidden actuator semantics are outside the revalidation fingerprint (critical for drift)

**Location:** `experimental/phase15/model.py:51` (`commands` map uses caller encoding), `experimental/phase15/study.py:140–150` (`lower` from `claims`, then revalidate `info != scan(...)`), `discover.py:313` (`opaque` recorded, polarity not recorded).  
**Observed:** `info` contains `opaque: true/false` but no observed actuator encoding. Flipping a target's polarity after calibration left `scan(...) == info` unchanged: **0/20** rescans detected; **20/20** executed the stale command and failed independent grading. In contrast, structural changes (state drift, added control file, record tamper, schema change) were caught 20/20 by the full re-scan because `info["files"]` includes inode/mode/size/mtime.  
**Minimal correction:** Store calibration evidence and an encoding fingerprint in the model/receipt; re-probe on any freshness mismatch or action failure; never apply an actuator encoding that is not tied to a recent observation.

### F-ARCH-04 — Phase-15 archive integrity is broken as committed (critical for reproducibility)

**Location:** `reports/phase15/raw/baseline_hashes.json`; `experimental/phase15/review.py:75–76`; affected committed files include `reports/phase14/ISSUE_LEDGER.json`, `reports/phase14/raw/experience.jsonl`, `reports/phase14/raw/interventions.csv`, `reports/phase14/raw/language.json`, `reports/phase14/raw/regression.json`, `reports/phase14/raw/summary.json`.  
**Observed:** Running `python3 experimental/phase15/review.py` exits 1 at the first hash assertion. **6/140** stored hashes do not match the files in the checked-out commit (`git show 61833cf` and `HEAD` both have the same actual hashes noted in `data/logs/phase15_review.err`). The baseline hashes appear to have been generated from uncommitted versions before the baseline was frozen.  
**Consequence:** The Phase-15 "Verified archive" claim cannot be reproduced from the commit alone; downstream Phase-15 numbers must be marked unverified historical evidence.  
**Minimal correction:** Regenerate baseline hashes from the exact committed tree, pin them with the commit, and run `review.py` in CI on a clean checkout before reporting qualification.

### F-ARCH-05 — No closed-loop observation or belief correction (high)

**Location:** `src/session.rs:22–215`; `src/exec.rs`; only Phase-15 Python `study.py` performs a re-scan.  
**Observed:** `Session::observe()` returns the *model* state. There is no API to feed an external observation, update a rule, reconcile a state mismatch, quarantine dependent predictions, or roll back physical effects. Our partial-model long-horizon runs had **60,073/60,162** wrong accepted states; the engine never detected one. In the API, after divergence the only safe recovery is to throw away the program/session and construct a new model externally.  
**Minimal correction:** Add an explicit belief/observation layer separate from the deterministic executor: observations, freshness stamps, differential checks, rule-update transactions, dependent-prediction invalidation, and a quarantine state.

### F-ARCH-06 — Verification does not bind to runtime guard/receipt (high)

**Location:** `src/verify.rs`; README limitation lines 224–227; `scripts/receipts.py` not called from Rust core.  
**Observed:** The Rust `check_plan` runs on a state snapshot; it has no clock, environment version, check-to-use guard, or cryptographic receipt. README itself notes Git check-to-use races and that guards are optional Python.  
**Consequence:** Even a correct pre-flight SAFE can become stale before execution ("time-of-check to time-of-use"). Our drift test could only simulate revalidation at the Python harness level.  
**Minimal correction:** Make freshness/receipt a first-class precondition on any delegated action; fail closed on stale receipts; add atomic/compare-and-swap guard support where the target platform provides it.

### F-ARCH-07 — Phase-15 scripts are tied to Linux/WSL even though the repository targets macOS/Linux

**Location:** `experimental/phase15/study.py:63` (`/proc/<pid>/stat`), `experimental/phase15/neural.py:11`, `experimental/phase15/reuse.py:130`, `experimental/phase15/control.py:8` (`os.sched_getaffinity`), `experimental/phase15/build.sh:7` (`sha256sum`), `REPRODUCE.md` ("GNU time", WSL assumptions).  
**Observed:** The archive verifier and checks run on macOS (checks pass; review fails on hash), but the full Phase-15 benchmark/model drivers cannot be reproduced on this Apple Silicon environment without porting process CPU/RSS probes and affinity calls.  
**Minimal correction:** Use portable resource collection (e.g., `psutil`/Mach APIs/`time -l`), abstract platform-specific probes, and make the reproduction guide platform-explicit.

### F-ARCH-08 — Semantic compiler is a brittle regex template (medium)

**Location:** `experimental/phase15/discover.py:16–101` (`goal`).  
**Observed:** Independent 24-prompt test: **22/24** overall; **10/12** supported paraphrases accepted correctly; **12/12** ambiguous/conflicting/unsupported prompts correctly refused. Failures on supported prompts include a preservation clause with "unchanged" and a latency-optimization paraphrase; the grammar is exact, not semantic. Refusal is fail-closed, which is good, but recall is limited.  
**Minimal correction:** Replace the regex with a checked intent schema plus a model-assisted proposal that is validated by the same fail-closed clauses; add a larger independently authored paraphrase suite.

### F-ARCH-09 — Planner default can be non-optimal for weighted objectives (medium)

**Location:** `src/search.rs` (`bfs`, `best_first`, `beam`, `mcts`), `src/main.rs:204` default `algo=bfs`.  
**Observed:** On 40 independent weighted 1-D planning tasks, UCS and A* found the true minimum cost **40/40**; BFS and beam only **19/40** (47.5%) and MCTS **0/40**; all found a valid plan. This is expected for unit-step BFS, but the CLI default is BFS and reports `found`, not optimality status by algorithm.  
**Minimal correction:** Default to UCS/A* when action costs vary; surface `optimality`/algorithm caveat in plan output; benchmark MCTS reward shaping before using it for goal satisfaction.

### F-ARCH-10 — RL/cheapRL is documentation only (critical for training claim)

**Location:** `reports/phase10/CHEAPRL_INTERFACE.md`; `src/session.rs`; `examples/trajectory.rs`; README line 235 ("No ... Gymnasium/Python RL binding").  
**Observed:** No Python RL package, no Gym/Gymnasium environment, no Q-learning/PPO code, no admission filter, no reward validation. The only RL-adjacent code is in-process reset/fork/step/verify primitives and a one-shot stdin bridge. `cheapRL` does not appear as an implementation in `src/`, `experimental/`, or dependencies.  
**Minimal correction:** Do not claim RL integration until there is a tested environment adapter, reward provenance, terminal/reset semantics against a real or independently executable environment, and an admission/quarantine gate.

### F-ARCH-11 — Discovery snapshot is over-broad and can false-trigger on metadata (medium)

**Location:** `discover.py:122–129` includes inode, mode, size, mtime for every top-level file in `info["files"]`; `study.py:150` compares the entire dict.  
**Observed:** Phase-15's own report records 18 false stops after Git status inspection refreshed metadata (fixed with `GIT_OPTIONAL_LOCKS=0`). Our record-tamper drift test was detected because file metadata changed, not because semantic state was understood. Any unrelated metadata-only change (touch, lock, backup) blocks the plan.  
**Minimal correction:** Separate semantic snapshot from filesystem metadata; include only relevant artifacts and semantic fields in the model fingerprint; treat unrelated file changes as warnings, not automatic plan blocks.

### F-ARCH-12 — Unmodeled actions/variables are conservative but easy to misread (medium)

**Location:** `src/verify.rs:104–105`, `:144–150`, `:203–210`; `reports/GRAPH_IR_SPECIFICATION.md`.  
**Observed:** If the model is complete but wrong (omitted mechanism not marked `unmodeled`), verification cannot know; if any element is marked `unmodeled`, verification returns UNKNOWN globally even if the queried action is unrelated. This is conservative and correct for its scope, but gives users only a binary modeling flag, not coverage per action/state/goal.  
**Minimal correction:** Per-query coverage/provenance rather than program-global `unmodeled`; require author declarations per rule/action and preserve them in verdicts.

### F-ARCH-13 — Resource bounds are present but not end-to-end (medium)

**Location:** `src/compile.rs` caps, `src/main.rs` action/input caps, `examples/model15.rs:26–27` (12 slots/16 actions), `reports/phase15/WORLD_MODEL_REUSE.md` (5,000 requests only; "hard aggregate process control unresolved").  
**Observed:** We did not exhaust memory or run an extended soak. Our measured CLI bench peak RSS was ~4.4 MiB for a small bench; Phase-15's own report flags sustained process-control limits. Python discovery/calibration runs many subprocesses/DB connections and has no unified aggregate timeout.  
**Minimal correction:** Add process-level CPU/memory/wall budgets around adapters and discovery, not only inside the Rust Session; add long-running soak tests with cancellation.

### F-ARCH-14 — Documentation drift (low/medium)

**Location:** `README.md:210` says 36 tests; actual `cargo test` reports 68. README repository layout omits `experimental/phase15` as a system layer and says "scripts: optional importers" even though real-world adapters are narrow experimental Python.  
**Minimal correction:** Generate the test count and layout from a checked script or CI; keep the README's "current milestone" section pinned to the evaluated commit.

---

## 4. Security / trust-boundary review

| Area | Inspection result |
|---|---|
| **Discovery path traversal / symlinks** | `discover.read` uses `O_NOFOLLOW`, checks regular file, link count 1, 32 KiB cap; `inventory` rejects symlinks except `.current` marker. `phase15/checks.py` passes traversal/symlink/injection probes. Good fail-closed hygiene within its trusted-root assumption. |
| **Git commands** | Phase-15 uses restricted `-c` options and environment (`GIT_CONFIG_NOSYSTEM`, `GIT_OPTIONAL_LOCKS=0`) in discovery; execution of Git operations is in Python harness, not Rust. Race between check and use remains as README admits. |
| **SQLite** | Discovery opens read-only immutable files, disables trusted schema/query_only; refuses triggers in `inspect`. Our real SQLite trigger was invisible to the automatic constructor (correct refusal) and defeated a partial model (false SAFE). |
| **Trusted input assumption** | Graph IR expressions are a finite DSL, no arbitrary code execution, no loops beyond finite aggregates, parser nesting/token limits. Compilation can still allocate proportional to declared domains; external supervision is required. |
| **Prompt injection** | Fixture `notes` file contains injection text; we found no code path that feeds it to a model in the tested arms. The Phase-15 scanner ignores file bodies except known schemas. This is good, but the model-assisted prompts in `neural.py` are built from user text plus entity names and would need strict output validation for arbitrary deployments. |
| **Oracle dishonesty** | `model.refine` trusts its `probe` callback. `phase15/checks.py` itself demonstrates a "convincing dishonest binary oracle remains possible" (`refine(lambda i,a: a)` yields polarity 0). A consistent false observation source defeats calibration; no independent cross-check against physical readback exists beyond the callback. |
| **Archive integrity** | Fails 6/140 baseline hash checks; see F-ARCH-04. |
| **Unsafe fallback** | Core `verify` defaults to UNKNOWN on unmodeled/budget; no silent unsafe accept observed in our exact tests. Main real-world risk is semantic, not memory-safety: treating MODEL_SAFE as reality. |
| **Nondeterminism** | Core deterministic; MCTS seeded; no concurrency in executor. Python harness uses OS scheduling/mtime; not part of model semantics. |
| **Error suppression** | Core returns typed errors; no swallowed errors observed. Discovery catches some broad `ValueError` and reports errors in study; malformed data can abort a trial rather than structured response (phase15 report admits this). |
| **Dead/duplicate paths** | Many historical Phase 1–14 scripts/reports remain in the branch; not all are wired to the latest pipeline. `src/search.rs` has multiple algorithms; some are not optimal (see F-ARCH-09). Documentation refers to old counts. |

---

## 5. Previous benchmark claims: reproducibility audit

| Claim / source | Independent finding |
|---|---|
| README/core: 100,000 differential transitions zero mismatches | Consistent with our independent **192,000** transitions and 68 passing tests; core claim is credible for the declared semantics. |
| README: compile-once incremental speedups, branch memory sharing | Our release bench confirmed large sparse speedups (e.g. local 10,000 entities batch 1: 462×; local 100 entities batch 100: 0.69× slower than reference). Directionally consistent, workload-dependent. |
| Phase-15: "Verified archive" / 54/60 overall, 54/54 eligible | **Not independently verified.** `review.py` aborts on baseline hash mismatch before reaching the claims. Our own independent 24-fixture activation study found 24/24 calibrated, 19/24 default, 0/12 unfamiliar; qualitatively consistent with "narrow calibrated family works" but not a reproduction of 54/60. |
| Phase-15: archive check `checks.py` passes | Independently rerun on macOS: passed (`data/logs/phase15_checks.txt`). |
| Phase-15: model/Qwen trials | **Not reproduced.** No local model weights/infrastructure; scripts use Linux `/proc`; K marked BLOCKED. Treat archived model claims as unverified. |
| Phase-14/13 and earlier phase reports | Not rerun in full; they depend on historical binaries/weights outside Git (`REPRODUCE.md` itself says so). Their numbers are archived evidence only. |

---

## 6. Audit conclusion

The deterministic Rust core is the strongest and most trustworthy part of the repository. The phase-15 Python layer adds real, useful narrow mechanisms (safe scanner, monotone activation lowering, three-probe calibration, exact cache, independent grading), but it is **adapter-authored and ontology-bounded**, not an automatic world-model learner. The critical architectural gap is the absence of a truth/observation boundary: the system can verify its own model perfectly while being wrong about the world, and it does not notice until an external grader does.
