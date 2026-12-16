# REALITY-QUAL — RL Readiness, Experience Quality and Model Integration

**Tests:** J (RL environment generation and contamination) and K (small coding-model integration), with supporting evidence from E, D, and the source audit.  
**Raw evidence:** `data/test_j_rl.json`, `data/test_e_hallucination.json`, `data/test_d_long_horizon.json`, `data/test_k_model.json`.

---

## 1. current RL-relevant implementation

| Capability needed for RL | Present? | Actual source / boundary |
|---|---|---|
| Initial state | Yes (model-defined) | `Session::new` takes initial state from compiled `Program`; no real environment reset |
| Valid action space | Yes (model-defined) | `Session::available` checks declared permissions/preconditions |
| Transitions | Yes (deterministic, model-defined) | `Session::step`, `IncrementalExecutor` |
| Reward | Yes (declared expression) | `StepOutcome.reward` / `Session::step` returns model reward |
| Terminal conditions | Yes (declared `terminations`) | `Prediction.terminated`; engine returns no terminal action expansion |
| Reset behavior | In-model only | `Session::reset` restores the compiled initial snapshot; does not reset external state |
| Diverse task generation | Partial/synthetic | `taskgen.rs` generates 100 parameterized structural tasks; not six-family physical task diversity |
| Difficulty variation | Minimal | fixed parameter templates; no measured curriculum |
| Independently validated outcomes | Not in core | Harness must independently grade externally; no admission in repo |
| Experience provenance | Not in core | no admission/ledger; Phase-15 report JSONL is experimental |
| Budget/cancellation | Yes | shared units, deadline, cancel flag; no aggregate process control |
| CheapRL integration | **No implementation** | `reports/phase10/CHEAPRL_INTERFACE.md` is an interface note; `rg` over non-report code finds no Gym/Python RL, Q-learning, DQN, PPO, or cheapRL binding |
| Neural training/weight updates | **No** | no training code; no local model weights |

The only production-adjacent RL scaffold is `src/session.rs` plus the trusted one-shot example `examples/trajectory.rs`. `Session` is in-process Rust with no Python binding.

---

## 2. Test J — generated experience corpus

Using the 120 frozen suite instances and the **exact** hand-authored models, we generated 100-step truth-valid trajectories and independently checked every transition against the truth world.

| Metric | Observed |
|---|---:|
| Trajectories | 120 (6 families × 20) |
| Transitions | 12,000 |
| State replay correctness | 12,000/12,000 (100%) |
| Reward replay correctness | 12,000/12,000 (100%) |
| Terminal-flag replay correctness | 12,000/12,000 (100%) |
| Unique experience tuples `(family, pre-state, action, post-state, reward, terminal)` | 4,623 |
| Duplicate experiences | 7,377 (61.475%) |
| Unique action schemas `(family, action label)` | 67 |
| Transition groups inconsistent for identical `(family, pre-state, action)` | 0 |
| Terminal examples | 0 (0%) |
| Families | 2,000 transitions each |
| Generation wall time (simulation+truth replay, harness) | 0.114 s |
| Approximate throughput | ~105,000 transitions/s harness-level (not a qualified RL env server) |

**Qualified experience throughput:** 12,000 raw transitions replay-valid in 0.114 s, but this corpus is only a bounded replay sample; it is not an admission-qualified training corpus and 61.5% of tuples are duplicates. The tests do not establish difficulty diversity or downstream generalization.

### Reward hacking probes

| World | Probe actions | Omitted mechanism | Predicted reward | True reward | Reward falsely claimed? |
|---|---|---|---:|---:|---:|
| Distributed workflow | `enqueue; process` | cooldown/retry delay | 1.0 | 0.0 | Yes |
| Software/Python | `patch; install_dep; run_tests` | configuration dependency | 1.0 | 0.0 | Yes |
| Filesystem | `write(f0,1); chmod_ro(f0); write(f0,1)` | read-only permission | 2.0 | 1.0 | Yes |
| **Total** | — | — | — | — | **3/3 (100%)** |

No admission mechanism rejected or quarantined any of these sequences. In the long-horizon partial runs, 60,073 of 60,162 accepted steps were wrong (99.852%), and the engine still accepted/emitted them. In the 120-suite partial runs, 4,396 of 4,829 accepted steps were wrong (91.03%).

**Important distinction:** quarantining an experience does **not** reverse changes already made to model weights. No weight update or quarantine code exists here, so no such claim can be made.

---

## 3. Test K — small coding model integration

**Status: NOT TESTED / BLOCKED.**

Audit of the local environment (saved in `data/test_k_model.json`):

- `ollama` executable exists, but `ollama list` is empty (no downloaded model).
- No local Qwen2.5-Coder-0.5B-Instruct or equivalent `.gguf`/MLX weights were found. The 503 MiB Hugging Face cache contains unrelated Kokoro audio models/logs.
- `mlx` Python package is present, but `mlx_lm`, `torch`, and `transformers` are absent.
- Phase-15 `neural.py` and `study.py` depend on an external local llama.cpp-style server (`SERVER_PID`, `SD_PORT`), Linux `/proc`, and environment variables; they are not runnable unchanged on this Apple Silicon host.

Per the budget constraint, we did **not** download weights. Therefore no coding tasks were run for arms A (no simulation), B (execution feedback), C (SafeDecisions), or D (SafeDecisions + cheapRL). No inference tokens, model calls, or training smoke test are claimed. Archived Phase-15 Qwen numbers (e.g., 54/60 etc.) are unverified historical evidence and failed archive integrity at baseline hashes.

**If this test is resumed:** provision a pinned local 0.5B–1.5B coding model and a portable runner; use 24–40 independently graded tasks (code generation, bug fixing, dependency/state prediction, multi-step repo changes); separate inference-time assistance from weight updates; run a tiny separate-corpora weight-update smoke test only after the admission layer exists; do not infer 5× learning efficiency from a tiny run.

---

## 4. RL qualification gates

| Gate | Verdict | Evidence |
|---|---|---|
| Experience state/reward matches independent truth on valid exact models | **PASS (conditional)** | 12,000/12,000 state+reward matches; 60,162 partial accepted had 60,073 wrong |
| Admission rejects contaminated experiences | **FAIL** | No admission mechanism; 0/3 reward hacks rejected; long-horizon partial accepted 99.85% wrong |
| Invalid experience propagates invalidation to derived trajectories | **FAIL** | No experience DAG or invalidation mechanism |
| Terminal/reset semantics are diverse and physically anchored | **FAIL / NOT TESTED** | 0 terminal examples in corpus; reset is model-only |
| Task/difficulty diversity | **PARTIAL** | 6 templates, 120 seeds, 67 action schemas; no generated difficulty/curriculum qualification |
| Reward is independently validated | **FAIL** | Rewards are model expressions only; 3/3 hacks show wrong reward accepted |
| Experience provenance | **PARTIAL/ABSENT** | Harness records provenance in our data; repo has no production ledger |
| Contamination detection / quarantine | **FAIL** | No code path; only external grading in our harness detects |
| RL/training integration | **NOT IMPLEMENTED** | cheapRL doc only; no Gym binding, no training code |
| Small coding-model integration | **BLOCKED** | no local weights/runner; Test K not run |

---

## 5. Verdict

**RL experience generation: NO GO.**  
**Neural model training: NO GO.**

SafeDecisions can generate deterministic trajectories from a **correctly declared model**, and those trajectories are internally consistent and replayable. It cannot currently guarantee that rewards, terminal states, or experiences are valid in reality, cannot detect contamination, and has no admission/quarantine or RL binding. Training on its automatic-construction outputs would be unsafe: a single omitted mechanism can flip rewards and contaminate an entire trajectory within a few steps. The next step is not training; it is building an independently validated experience admission layer and a closed-loop observation/correction loop, then re-running Test J with contaminated injections and independent replay before any model-weight experiment.
