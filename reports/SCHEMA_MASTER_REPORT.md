# SCHEMA Master Report — Independent Reverse Engineering and Reality Qualification

**Date:** 2026-12-14, Apple M5 / 16 GB / macOS 26.6.2, Python 3.12.15 venv.  
**Upstream:** `https://github.com/guanning03/Schema`, commit `7378c651dde2279d41b6e5db1cba684fbcff1757` (2026-10-06), MIT license.  
**Paper / project:** arXiv:2609.39140; schema-harness.github.io (fetched, but source code and independent tests govern this report).  
**SafeDecisions baseline:** `1da5337d85afa272182e8027dfb10b032b4d97ca`; isolated branch/worktree `research/schema-independent-evaluation`; no production Rust core changes.  
**Workspace:** `research/schema-eval/` (`upstream/`, `harness/`, `environments/`, `experiments/`, `results/`, `traces/`); reports in `reports/SCHEMA_*.md`.  
**Model provider:** Existing authenticated Codex CLI 0.177.4 (ChatGPT login), model `gpt-6.3-astra`, reasoning `low`; Claude Code was present but not authenticated. No paid API key or new purchase. All calls/tokens/latency recorded from Codex `turn.completed` events. Credential copies removed before commit.  
**Frozen manifest:** `research/schema-eval/results/environment_manifest.json`; raw results in `research/schema-eval/results/`.

---

## 1. Executive verdict

Schema is a **real interactive program-induction harness**: an LLM writes an executable Python world model, the harness backtests it on recorded interaction history, plans inside it, executes actions, and compares each action's prediction to the environment response. It is **not** a general deterministic learner and its intelligence is overwhelmingly the external coding model.

**Positive evidence:** Native Schema cleared 1 level of ls20 and 2 levels each of vc33 and sc25 within 30–40 actions, including first-level clearances at 13, 7 and 20 actions (vs bundled `baseline_actions` 22, 7, 36). In our independent six-family bridge, 4/7 selected dev instances reached 100% held-out accuracy through 10,000 steps at 4 model turns/32 actions, and hidden actuator drift was detected 4/4 after 1–8 actions.

**Negative evidence:** At the primary budget (2 turns/12 actions), bridge construction succeeded on **2/36 (5.6%)** held-out exact models (0/18 sealed), first held-out error median 4, and **76.3% of emitted held-out predictions were wrong**. Backtest-100% did **not** mean correct: 2/4 primary and 6/7 budget-curve backtest-perfect models failed held-out immediately (`software_systems-3`: 32/32 backtest, 0% held-out). Counterexample repairs made backtest 100% in 5/5 cases but generalized 4/5; all 4 drift repairs generalized only 2–8% at 100 steps. Native ARC runs never won a full game and consumed 21.6M cumulative input tokens in 41 turns, with context growing to ~1.8M tokens in the last sc25 turn. Generated model code achieved a **confirmed sandbox escape** reading an arbitrary disposable file; Codex runs copy `auth.json` inside the agent-readable workdir, and `run_shell`/`run_python` permit full filesystem/network by design.

**Bottom line:** Schema solves a problem SafeDecisions does not — **synthesizing executable, inspectable hypotheses from interaction and correcting them via mismatch feedback** — but it does not solve general reliable world modeling, model-completeness detection, calibrated uncertainty, transfer, or safe execution. The right decision is **CONDITIONAL GO: adapt selected mechanisms after security and validation hardening; do not adopt Schema as the core**.

---

## 2. Installation, provenance and scope

- Upstream cloned into isolated `research/schema-eval/upstream/`; commit/status/license recorded in `results/repo_state.json`. Upstream is MIT; no weights/credentials committed.
- ARC dependency install succeeded on Python 3.12 macOS arm64 (arc-agi 0.9.8, arcengine 0.9.3, numpy, pydantic, rich; freeze in `results/dependencies_freeze.txt`). `compileall` passed.
- Native ARC runs used `python -m agent.world_model.solve --provider codex-cli --model gpt-6.3-astra --reasoning low --steps N --workdir ...`; `--provider claude` unavailable (not logged in).
- **Blocked:** DiG-bench (no `DIGBENCH_API_TOKEN`), MazeBench (no Linux/`bwrap`/Maze engine; Node present). Both marked blocked, not failed.
- **36 unfamiliar environments:** built and frozen across six families (unknown state machines, filesystems, databases, software systems, resource management, distributed workflows), 18 dev + 18 sealed. Native Schema cannot consume raw-vector observations; the 36-environment tests use our explicitly separated **experimental Schema-style bridge** (`harness/generic_agent.py`), not upstream Schema code. Native vs bridge results are never pooled.

---

## 3. Key measured results

### Native ARC bounded reproduction

| Game | Actions / turns | First level at action/turn | Levels cleared / total | Mispredictions detected | Input tokens (sum) | Wall |
|---|---:|---:|---:|---:|---:|---:|
| ls20 | 30 / 6 | 13 / 3 | 1 / 7 | 4 | 785,759 | 112.7 s |
| vc33 | 30 / 12 | 7 / 5 | 2 / 7 | 8 | 3,151,829 | 197.8 s |
| sc25 | 40 / 23 | 20 / 14 | 2 / 6 | 18 | 17,703,459 | 399.5 s |

All three generated executable final models (789–1,687 B), ran real backtests (6–14 per run), recorded per-turn git commits/tags/snapshots, compared every committed action to predicted grid/flags, and dropped remaining actions on mismatch. Full game completion was not reached; long-horizon frozen-model ARC evaluation was not run.

### Independent 36-environment bridge

| Metric | Primary (2 turns/12 actions) | Extended subset (4 turns/32 actions, 7) |
|---|---:|---:|
| Instances | 36 (18 dev/18 sealed) | 7 (4 dev/3 sealed) |
| Model calls | 72 | 28 |
| Actions | 432 | 224 |
| Input tokens (sum) | 609,336 | 249,178 |
| Exact held-out through 100 steps | 2/36 (5.6%; dev 2/18, sealed 0/18) | 4/7 (57.1%; dev 4/4, sealed 0/3) |
| Exact through 10,000 steps | 2/36 | 4/7 |
| First held-out error median | 4 (range 1–13) | 20 (failures: 1, 20, 32) |
| Wrong emitted predictions on 100-step heldout | 76.3% (2,746/3,600) | 28.0% (196/700) |
| Backtest-100% runs | 4/36 | 5/7 |
| Backtest-100% but heldout wrong | 2/4 | 1/5 |

Budget curve (6 dev, 0→5→20 actions with 1–2 turns): held-out 100-step complete **0/6 → 0/6 → 1/6**; backtest-100% despite heldout failure was common (6/7 at budget 5). Budget 32/4 turns solved 4 dev cases, 0/3 sealed. A full nested 0/1/5/10/20/50/100 curve was **not completed**; 1, 10, 50, 100 are NOT TESTED.

### Counterexample correction, drift, transfer, model dependence

- **Counterexample repair:** 5/5 repairs made backtest 100%, 4/5 reached 100% heldout; `filesystem-0` stayed 5% (fit the example, not the rule). `software_systems-3` showed no mismatch in 200 continuation steps from post-history state but failed from initial at step 1.
- **Hidden actuator swap:** 4/4 detected after 1–8 actions; one wrong action executed at detection; one-shot repair fit history 33–40/40 but post-repair heldout was only 2–8%.
- **Transfer (bridge extension):** valid code transfer `databases-0→databases-3` improved heldout from 19% (fresh) to 100% at same budget; misleading code transfer stayed 19%; only one pair, not native Schema.
- **Model dependence:** at same 4-turn/32-action budget, `gpt-6.2-sol` achieved 0/2 complete (heldout100 0.62 and 0.29) where `gpt-6.3-astra` achieved 2/2 complete. No no-Schema baseline was run, so harness vs model attribution is incomplete; it is clearly model-sensitive.

### Security / correctness audits

- `backtest_rollout` exact/mismatch checks and BFS optimal 3-step plan passed.
- Generated-model Python restricted-builtins **failed**: arbitrary disposable file read via `catch_warnings().__builtins__['open']` (`sandbox_escape_read_file=true`).
- Codex driver copies `~/.codex/auth.json` to `workdir/codex_home/auth.json`; `read_file`/`run_shell` can read workdir; `run_shell`/`run_python` intentionally have full shell/network; optional jail is Claude-only.
- No credentials or upstream caches committed; see `SCHEMA_ARCHITECTURE.md`, `SCHEMA_FAILURE_ATLAS.md`.

---

## 4. Research qualification scorecard

| Dimension | Target (min/exceptional) | Observed | Verdict |
|---|--- |---:|---|---|
| Unfamiliar environment construction | 80% / 95% | Bridge 5.6% primary, 57.1% selected extended (0% sealed); native ARC 3/3 partial levels but not six-family/general | **FAIL** (targets), **PARTIAL** (mechanism works with budget) |
| Accepted transition accuracy | 95% / 99.9% | Bridge primary 23.7% correct heldout 100-step, extended 72%; native live actions 70% correct overall (30/100 mismatches) | **FAIL** |
| Acceptance coverage | 80% / 95% | 100% emitted; verified/exact coverage only 2/36 primary, 4/7 extended | **PARTIAL / FAIL for verified coverage** |
| Counterfactual accuracy | 95% / 99.9% | Bridge held-out random-action accuracy is the operational proxy: 23.7% / 72%; extended selected only | **FAIL** |
| Observation reduction vs random | 3× / 10× | No random baseline run; bridge data efficiency not demonstrated | **NOT TESTED / INSUFFICIENT EVIDENCE** |
| Complete 100-step fidelity | 98% / 99.9% | 2/36 primary (5.6%); 4/7 extended (57.1%) | **FAIL** |
| Complete 1,000-step fidelity | 95% / 99% | Same 2/36, 4/7 | **FAIL** |
| Complete 10,000-step fidelity | 90% / 99% | Same 2/36, 4/7 | **FAIL** |
| Hallucination detection recall | 95% / 99.9% | Native executed mismatch 100% detected **after** action; bridge offline 0%; backtest false confidence common | **PARTIAL** (post-action only) |
| Silent hallucination rate | <1% / <0.1% | Bridge frozen heldout wrong: 76.3% primary, 28.0% extended; native first wrong action executed per mismatch | **FAIL** |
| Hidden change detection | 90% / 99% | Bridge 4/4 detected after 1–8 actions; native not tested; SafeDecisions was 0/20 | **PASS (bridge, small n)** |
| Knowledge transfer efficiency | 2× / 10× | One bridge pair 19%→100% heldout; no native transfer; misleading 19%; no token/speedup measured | **INSUFFICIENT EVIDENCE / PARTIAL** |
| Reward-hacking rejection | 95% / 100% | No reward channel; native no admission; not testable | **NOT TESTED** |

---

## 5. Answers to the 15 executive questions

1. **Does Schema actually understand unfamiliar environments?** Partially. It induces executable programs that predict held-out behavior on some unfamiliar mechanisms (4/7 extended dev, 2/36 tight-budget), but sealed generalization failed (0/3, 0/18) and 76% of tight-budget held-out predictions were wrong. It does not build a validated semantic understanding; it synthesizes and tests code via an LLM.
2. **Can it discover rules without manually written knowledge adapters?** Yes, in principle: the LLM writes transition rules from raw grid/vector interaction; native ARC and bridge prove executable program induction without per-rule adapters. But the harness is still benchmark-adapted, prompts/tool semantics are human-written, and a diagnostic Python bridge was needed for non-grid families.
3. **How much data does it require?** Bridge: 0 actions ≈0% held-out; 5 actions still ≈0–6% held-out; 20 actions solved 1/6; 32 actions/4 turns solved 4/7 selected dev, 0/3 sealed. Native ARC cleared levels after 7–20 actions. No 90/95/99% threshold budget was established.
4. **How long can it predict reality correctly?** With successful 4-turn/32-action bridge models: 4/7 matched all 10,000 held-out steps; tight-budget only 2/36. Native ARC was bounded to 30–40 actions and never finished a game; no native 10k result.
5. **How much does it hallucinate?** Tight-budget frozen bridge: 76.3% wrong emitted predictions; extended: 28.0%. Native executed steps had 13.3%, 26.7%, 45.0% mispredictions, all detected after execution, so subsequent plans were truncated. Backtest-100% models frequently failed held-out immediately.
6. **Can it detect its own incorrect assumptions?** Yes, **reactively**: native detects every executed mismatch after the action and drops the rest of the plan; bridge drift 4/4 detected after 1–8 actions. It cannot detect an assumption before an action tests it, and has no UNKNOWN/confidence; it can miss wrong models indefinitely if evidence does not exercise the error (software_systems-3 no mismatch in 200 continuation steps yet 0% heldout from initial).
7. **Can it proactively discover hidden mechanisms?** Not by a deterministic component. The LLM may choose probing actions; there is no information-gain/completeness objective, multi-hypothesis discrimination, or systematic coverage guarantee. Hidden state can be represented only if the LLM thinks to include it.
8. **Can it transfer knowledge between unrelated environments?** Native Schema: **no**. Our bridge extension improved one same-family pair (19%→100%); misleading transfer gave 19%; cross-family/cross-structure transfer not tested. No applicability/invalidation framework exists.
9. **How expensive is world construction?** Native 3 arcs: 41 turns, 100 actions, 21.64M cumulative input tokens/tokens dominated by context; 710 s model-turn wall, no full game. Bridge primary: 72 calls, 609k input + 11k output, ~864 s for 36; extended 28 calls, 249k input, ~319 s for 7. Per verified environment is high; no token/price cap in Schema.
10. **How dependent on frontier model intelligence?** Strongly. No deterministic inductive engine exists; all rule synthesis/repair/probe decisions are coding-model outputs. `gpt-6.2-sol` failed 2/2 where `gpt-6.3-astra` solved 2/2 at the same budget. The harness is model-agnostic mechanically, but capability is model-bound.
11. **Can generated environments be trusted for RL?** No. No reward channel/admission/quarantine/invalidation; bridge held-out error high; native no full-game or held-out long-horizon qualification. Provenance is good but insufficient. NO GO.
12. **Which scientific problems does Schema solve that SafeDecisions cannot?** Executable rule synthesis from interaction, stateful hypothesis representation, reactive mismatch detection/plan truncation, and (in our extension, not native) some transfer via code reuse. It can discover mechanisms outside SafeDecisions' activation grammar.
13. **Which remain unsolved by both?** Calibrated uncertainty/UNKNOWN, general proactive falsification/active learning, multiple competing causal hypotheses, reliable unseen-family generalization, safe RL admission/reward validation, formal cross-environment applicability/invalidation, safe untrusted-code execution, and end-to-end cost efficiency for one-off tasks.
14. **What should we learn from Schema?** Keep world knowledge as executable, inspectable code; persist full interaction history/revisions; compare prediction to reality frequently and **stop plans on first mismatch**; feed mismatches back into model revision; maintain stateful hypotheses; use BFS planning inside the model; but add held-out validation, multi-hypothesis evidence, typed compilation, pre-execution guards, and real sandboxing.
15. **Would integrating its mechanisms provide a measurable advantage?** The evidence supports a measurable advantage in **acquiring mechanisms SafeDecisions cannot author automatically** and in **detecting executed changes** (bridge 4/4 vs SafeDecisions 0/20), provided inference is budgeted and validated. It would not provide a measurable advantage in execution speed, correctness, security, or RL readiness; naive integration would import significant failure and security risks. **Conditional GO for selected mechanisms only.**

---

## 6. Subjective ratings (supported by measured evidence; unqualified where insufficient)

| Dimension | Rating / 10 | Basis / qualification |
|---|---:|---|
| World construction | **5** | Native clears levels; bridge 2/36 tight, 4/7 extended dev but 0 sealed; strong mechanism, unreliable target-scale results |
| Rule discovery | **6** | Real executable synthesis and correction; overfits history, single hypothesis; frontier model dependent |
| Data efficiency | **3** | 0–5 actions useless, 32 actions solved only 4/7 dev; no 90/95/99 threshold; no random baseline |
| Knowledge transfer | **2** | No native transfer; one bridge pair positive, misleading pair neutral; insufficient evidence for general rating |
| Long-horizon fidelity | **4** | Exact when model is right (4/7 extended 10k); 2/36 primary; native 10k untested; sealed 0/3 |
| Hallucination prevention | **4** | Strong post-action containment; no pre-action prevention, no UNKNOWN; 76.3% wrong heldout tight budget, backtest false confidence |
| Computational efficiency | **4** | Fast deterministic execution once code exists; construction token/context cost enormous (17.7M input one game) and unbounded context in Codex path |
| RL readiness | **2** | No reward/admission/invalidation; heldout errors; only provenance is strong |

---

## 7. Final verdict

# **CONDITIONAL GO**

Adopt only selected mechanisms **after further qualification**:
- executable hypothesis synthesis as an LLM proposal layer feeding typed/validated candidate rules;
- persistent history/provenance and versioned snapshots;
- per-step prediction mismatch detection with plan truncation, upgraded to pre-execution guards for irreversible actions;
- counterexample-driven revision with multi-hypothesis evidence, held-out/active validation, and UNKNOWN/quarantine.

Do **not** adopt: backtest as verification of reality, single-hypothesis overwrite, restricted Python builtins as a sandbox, credentials inside agent workdir, uncapped LLM/token use, or native Schema as a general environment-construction system. **Do not integrate yet**: fix the security boundary and build the validation/hypothesis layer first.

---

## 8. Evidence map and reproduction

- Native traces: `research/schema-eval/traces/upstream_arc_{ls20,vc33,sc25}/` (events, notes, world_model, snapshots, usage_events, driver logs; credentials removed); summary `traces/upstream_reproduction_summary.json`.
- Bridge results: `results/bridge_episodes.jsonl` (36), `bridge_extended.jsonl` (7), `budget_curve.jsonl` (18), `counterexample_repair.jsonl` (6), `drift_repair.jsonl` (4), `transfer_bridge.jsonl` (2), `model_compare.jsonl` (2), `mechanism_audit.json`, `hallucination_metrics.json`, `summary.json`, `environment_manifest.json`.
- Reports: `SCHEMA_ARCHITECTURE.md`, `SCHEMA_NATIVE_REPRODUCTION.md`, `SCHEMA_UNFAMILIAR_WORLDS.md`, `SCHEMA_DATA_EFFICIENCY.md`, `SCHEMA_LONG_HORIZON.md`, `SCHEMA_HALLUCINATION_AUDIT.md`, `SCHEMA_TRANSFER_AND_DRIFT.md`, `SCHEMA_RL_READINESS.md`, `SCHEMA_FAILURE_ATLAS.md`, `SCHEMA_VS_SAFEDECISIONS.md`, `SCHEMA_INTEGRATION_RECOMMENDATION.md`.

```bash
# Native ARC (needs Codex auth and the local codex shim outside repo)
cd research/schema-eval/upstream/arc-agi-3
.../venv-schema/bin/python -m agent.world_model.solve --game ls20 --provider codex-cli \
  --model gpt-6.3-astra --reasoning low --steps 30 --workdir <trace-dir>

# Independent bridge
cd research/schema-eval
.../venv-schema/bin/python experiments/run_bridge_36.py --split development --turns 2 --actions 12
.../venv-schema/bin/python experiments/run_bridge_36.py --split sealed --turns 2 --actions 12
.../venv-schema/bin/python experiments/run_bridge_ext.py
.../venv-schema/bin/python experiments/run_budget_curve.py
.../venv-schema/bin/python experiments/test_counterexample_repair.py
.../venv-schema/bin/python experiments/test_drift_repair.py
.../venv-schema/bin/python experiments/test_transfer_bridge.py gpt-6.3-astra
```

**Closing note:** Schema is the first inspected system that genuinely operationalizes “world model as executable hypothesis + test + refute + revise” on unfamiliar inputs. That is the scientific mechanism worth learning. It is not a finished solution: its confidence comes from a coding model plus history backtest, not from an independent theory of reality.
