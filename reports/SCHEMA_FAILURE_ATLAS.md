# SCHEMA Failure Atlas

Each record below has an ID, environment/seed, reproduction command, expected vs actual, first divergence, source, root cause, evidence, consequence, and proposed fix. Bridge records use our experimental harness and are labeled so; native records use upstream Schema and Codex CLI.

---

## F-01 — Backtest-perfect model fails held-out immediately

| Field | Record |
|---|---|
| **ID / classification** | F-01 / overfit to interaction history; verification circularity; underlying model weakness |
| **Environment / seed** | Bridge `software_systems-3` (sealed, seed `20261214 + 300 + 3*17 = 20261365`); also `filesystem-0` and `databases-3` |
| **Reproduction** | `.../venv-schema/bin/python research/schema-eval/experiments/run_bridge_ext.py software_systems-3` (budget 4 turns/32 actions); raw `research/schema-eval/results/bridge_extended.jsonl` |
| **Expected** | A model that predicts all 32 observed transitions and is certified by backtest should predict unseen actions of the same environment with high accuracy |
| **Actual** | `software_systems-3`: backtest **32/32** correct (final), held-out 100-step accuracy **0.0**, first error at step **1**. Primary `filesystem-0`: backtest **12/12**, held-out first error step 2. Primary `databases-3`: backtest **12/12**, held-out first error step 1 |
| **Initial model** | Generated Python `world_model.py`; exact code stored in `results/bridge_extended.jsonl` / `bridge_episodes.jsonl` for each instance |
| **First incorrect prediction** | In `software_systems-3`, held-out first action: predicted observation vector differs from truth at first action; in `filesystem-0`, predicted write-on-read-only changed state while actual was no-op |
| **Counterexample** | Random held-out action sequence (seed+9999); available in `heldout.first_error` fields |
| **Detected?** | Not by the model during offline evaluation; Schema's native per-step check would only detect after executing that wrong action. Backtest did not reveal it |
| **Model revisions** | 4 turns / final code in record; no revision after held-out error because evaluation freezes the model |
| **Source** | `world.py:531–568` (`backtest_rollout` only replays recorded timeline); `tools.py:601–723`; prompt explicitly warns yet model still overfits; `SCHEMA_HALLUCINATION_AUDIT` |
| **Root cause** | Confirmed: the LLM fits observed action/state trajectories and does not necessarily encode the hidden mechanism; backtest is consistency-only. No held-out validation or exploration-coverage check exists before trusting a model |
| **Supporting evidence** | 2/4 primary backtest-100% models failed held-out; 6/7 budget-curve backtest-100% models failed held-out; native backtests 15/16, 25/25, 32/32 (public games) |
| **Downstream** | Planning from an overfit model produces wrong actions; RL experience contamination; false confidence |
| **Potential architectural solution** | Never treat backtest as certification; require held-out probes/validation suite and coverage/uncertainty; keep multiple hypotheses; use counterexample-guided active experiments; add explicit `UNKNOWN` when action/state coverage is low |

---

## F-02 — Model cannot detect its own incorrect assumption until an action is already executed

| Field | Record |
|---|---|
| **ID / classification** | F-02 / reactive verification; verification weakness |
| **Environment / seed** | Native ARC `ls20` (trace `traces/upstream_arc_ls20`), `vc33`, `sc25`; bridge drift `filesystem-1` etc. |
| **Reproduction** | `python -m agent.world_model.solve --game ls20 --provider codex-cli --model gpt-6.3-astra --reasoning low --steps 30 --workdir ...`; bridge: `python research/schema-eval/experiments/test_drift_repair.py` |
| **Expected** | Detect wrong model before mutating environment or at least not act on an unverified prediction |
| **Actual** | Native: mispredictions detected **after** action execution: 4/30, 8/30, 18/40 executed steps; remaining plan dropped. Bridge drift: first mismatch at action 1–8; one wrong action executed at detection before stopping |
| **First divergence** | `agent.py:175–231` (`_execute`) steps env then calls `_model_step_ok`; `agent.py:375–395` exact grid/flag compare |
| **Initial model** | Native final world models in `traces/upstream_arc_*/world_model.py`; bridge models in result JSONL |
| **Counterexample** | Mismatch grid/flags vs actual; documented in `model_mispredicted` events and `drift_repair.jsonl` |
| **Detected?** | Yes, after execution (all executed mismatches flagged in native traces); no pre-execution check against reality |
| **Model revisions** | Native each mismatch triggers next turn (backtest/edit); drift one-shot repair attempted |
| **Source** | `agent.py:175–231, 375–395`; `world.py:483–568` |
| **Root cause** | Confirmed design: the only ground truth is the environment response; Schema checks prediction after action, so the first wrong action cannot be prevented by model verification alone |
| **Supporting evidence** | Native event counts 4, 8, 18 `model_mispredicted`; bridge drift table 4 rows; SafeDecisions hidden-polarity re-scan 0/20 vs bridge 4/4 detection after action |
| **Downstream** | Wrong physical actions; possible irreversible side effects before correction |
| **Potential solution** | Add pre-execution guard when an action is irreversible; higher-level conservative policy for uncertain predictions; explicit uncertainty/abstention; external receipts |

---

## F-03 — Generated-model sandbox escape allows reading arbitrary files

| Field | Record |
|---|---|
| **ID / classification** | F-03 / implementation defect + security architecture; critical |
| **Environment / seed** | Disposable macOS temp dir; upstream `CodeWorldModel`; no real credentials/files read |
| **Reproduction** | `research/schema-eval/results/mechanism_audit.json`; code in `SCHEMA_ARCHITECTURE.md` security section |
| **Expected** | Restricted-builtins interpreter should prevent file/network/OS access from generated `world_model.py` |
| **Actual** | `sandbox_escape_read_file=true`: code traversed `().__class__.__base__.__subclasses__()` to `catch_warnings()._module.__builtins__['open']` and read a disposable marker file |
| **First divergence** | `world.py:17–43` `_SAFE_BUILTINS` omits `open` but exposes `getattr`/classes; not a true security boundary |
| **Initial model** | Malicious synthetic `step()` in temp test; no production model |
| **Counterexample** | Marker file `SECRET_MARKER` in disposable temp directory |
| **Detected?** | No; CodeWorldModel loaded and executed the code |
| **Model revisions** | None (security fixture) |
| **Source** | `arc-agi-3/agent/world_model/world.py:17–43, 36–43` |
| **Root cause** | Confirmed: Python-level restricted builtins is not a sandbox when full object introspection is available; `_safe_import` is insufficient against `__subclasses__` escape |
| **Supporting evidence** | `sandbox_escape_read_file=true`; `import os` direct was blocked (true) so tests cover both naive and escape attempts |
| **Downstream** | Generated model can read `codex_home/auth.json` (copied inside workdir), personal files, source code, and potentially execute OS operations if it reaches `__import__` via builtins dict |
| **Potential solution** | Execute generated code in a real OS/container sandbox (separate UID, seccomp/Landlock, no home/network mounts, syscall/CPU/memory limits); never copy credentials into workdir; use a non-Python capability model; audit with adversarial escape suite |

---

## F-04 — Credentials copied into agent-readable workdir and full shell/network tools

| Field | Record |
|---|---|
| **ID / classification** | F-04 / security design defect; critical |
| **Environment / seed** | Native Codex runs `traces/upstream_arc_*` (auth copies removed before commit) |
| **Reproduction** | Inspect `arc-agi-3/agent/world_model/codex_cli_driver.py:224,265–271`; during native run `workdir/codex_home/auth.json` existed and `read_file`/`grep` root is workdir (`tools.py:936–960`) |
| **Expected** | Agent tools should not be able to read model provider credentials or arbitrary host files |
| **Actual** | `CodexCliDriver` copies `~/.codex/auth.json` to `workdir/codex_home/auth.json`; `read_file` allows any path under workdir (does not protect `codex_home`); `run_shell`/`run_python` descriptions explicitly grant full filesystem/network (`tools.py:515,545–549`); `_sandbox_wrap` denies repo path only, not home/network |
| **First divergence** | Workdir layout (`codex_home` inside output workdir) + tool path policy |
| **Initial model** | N/A; environment configuration |
| **Counterexample** | `codex_home/auth.json` present in our native trace before cleanup; no secret values were inspected/logged |
| **Detected?** | No runtime prevention in source; we removed copies post-run |
| **Source** | `codex_cli_driver.py:224–327`, `tools.py:936–980, 1347–1415` |
| **Root cause** | Confirmed by source and observed file placement; security boundary relies on prompt discipline and optional OS sandbox that does not cover home/network |
| **Supporting evidence** | Trace file listing before cleanup; code lines |
| **Downstream** | A model could exfiltrate OAuth tokens, personal files, or credentials through generated code or shell |
| **Potential solution** | Store provider auth outside agent workdir with OS-level protection; deny read of auth paths in tools; use container jail for all providers including Codex; network egress allowlist; never pass full env/credentials to generated code |

---

## F-05 — Context/token cost grows linearly with turns; long sessions expensive

| Field | Record |
|---|---|
| **ID / classification** | F-05 / efficiency/architecture limitation; no context compaction in Codex path |
| **Environment / seed** | Native `sc25` trace (23 turns, 40 actions) |
| **Reproduction** | `python -m agent.world_model.solve --game sc25 --provider codex-cli --model gpt-6.3-astra --reasoning low --steps 40 --workdir ...`; `traces/upstream_reproduction_summary.json` |
| **Expected** | Per-turn token cost should remain bounded via compaction or summarization; long sessions should not exceed context limits |
| **Actual** | sc25 input tokens/turn 22,392 → 1,802,566; cumulative input 17,703,459 (16,940,928 cached); 399.5 s; output 71,499. vc33 3.15M input; ls20 786k |
| **First divergence** | Turn 1 vs last; `codex_home/exec_events.jsonl` usage per turn monotonically increasing; native events show 23 turns without context reset |
| **Initial model** | final 1,687 B model; progressive revisions |
| **Counterexample** | N/A |
| **Detected?** | Usage observable only in driver `exec_events.jsonl`; not surfaced as a budget or abort in Schema |
| **Source** | `codex_cli_driver.py:435–695` resumes one thread; no compaction; `agent.py` accumulates history/events; `solve.py` has no token budget |
| **Root cause** | Confirmed: one resumed conversation + full tool outputs/context; caching reduces billed input but not context size; Claude path may auto-compact, Codex path did not |
| **Supporting evidence** | per-turn input arrays in `traces/upstream_reproduction_summary.json` |
| **Downstream** | Cost blowup, context-window exhaustion, longer latencies, future agent failure; 23 turns already ~1.8M tokens per final turn |
| **Potential solution** | Deterministic context compaction (state summary + recent mismatches + notes/code only); token/time budgets per run/turn; cap history tool output; avoid resuming massive transcript; measure tokens/turn |

---

## F-06 — Native Schema is benchmark-specific; no generic unfamiliar-environment interface

| Field | Record |
|---|---|
| **ID / classification** | F-06 / unsupported capability / architecture limitation |
| **Environment / seed** | Upstream code audit; 36-family bridge attempt |
| **Reproduction** | `arc-agi-3/agent/world_model/agent.py` imports `FrameData`, uses 64×64 grid and actions 1–7; no CLI/API for arbitrary observation/action schemas |
| **Expected** | A generic environment-discovery harness could take initial observations/actions from unfamiliar software families |
| **Actual** | Native supports ARC, DiG, Maze with separate harnesses; no generic adapter. To test our 36 worlds we had to write an independent bridge, not use upstream code. DiG token and Maze Linux/bwrap/engine unavailable |
| **First divergence** | Interface/type level (`FrameData`, `GameState`, grid rendering), not an algorithm failure |
| **Initial model** | N/A |
| **Counterexample** | N/A |
| **Detected?** | Source audit confirmed |
| **Source** | `agent.py:1–20, 566–581`; `arc-agi-3/env/arc_env.py`; separate `digbench/`, `mazebench/` copies |
| **Root cause** | Confirmed: benchmark-specific architecture and prompts |
| **Supporting evidence** | `repo_state.json` blocked DiG/Maze; bridge required ~600 lines independent |
| **Downstream** | Public ARC success does not demonstrate general software-environment construction; the mission's six families are out of native scope |
| **Potential solution** | Keep Schema as an induction backend behind an environment contract (observations, actions, reset, step, side-effect flags) and build adapters per domain; do not infer generality from ARC |

---

## F-07 — Counterexample repair overfits the counterexample

| Field | Record |
|---|---|
| **ID / classification** | F-07 / model correction weakness; information limitation |
| **Environment / seed** | Bridge `filesystem-0` (dev), `databases-0/3`, etc.; drift 4 dev instances |
| **Reproduction** | `python research/schema-eval/experiments/test_counterexample_repair.py`; `test_drift_repair.py` |
| **Expected** | After a counterexample, repaired model should generalize the corrected rule to new held-out trajectories |
| **Actual** | Counterexample repair: all 5 histories backtest 100%; 4/5 heldout 100%, `filesystem-0` heldout **5%**. Drift repair: all 4 histories backtest 100%, heldout **2–8%** |
| **First divergence** | Repair edits code to fit reported mismatch/history; not the underlying hidden rule |
| **Initial model** | `bridge_episodes.jsonl`/`bridge_extended.jsonl` code |
| **Counterexample** | First held-out mismatch in `counterexample_repair.jsonl`/`drift_repair.jsonl` |
| **Detected?** | Yes, repair call made; but repair did not generalize |
| **Model revisions** | One new model per case; no multi-hypothesis/independent validation |
| **Source** | Schema native edits single `world_model.py` (`tools.py:980–1020`), backtest history only (`world.py:531–568`); bridge analog |
| **Root cause** | Confirmed: LLM overfits provided evidence; no active experiments after repair, no validation suite, no competing hypotheses |
| **Supporting evidence** | Tables in `SCHEMA_TRANSFER_AND_DRIFT.md` |
| **Downstream** | Hidden drift/repair can leave system confidently wrong; repeated failures |
| **Potential solution** | After repair, generate discriminating validation actions automatically (information gain), test on held-out trajectories, retain multiple hypotheses, require coverage before accepting; add structural rule edits tied to causal variables |

---

## F-08 — Bridge construction at tight budget fails most sealed unfamiliar instances

| Field | Record |
|---|---|
| **ID / classification** | F-08 / insufficient active exploration + LLM synthesis limitation; evaluation budget |
| **Environment / seed** | 36 frozen instances, 2 turns/12 actions; sealed 18 |
| **Reproduction** | `python research/schema-eval/experiments/run_bridge_36.py --split sealed --turns 2 --actions 12`; raw `results/bridge_episodes.jsonl` |
| **Expected** | 80%/95% construction target |
| **Actual** | 2/36 complete at held-out 100+ steps (both dev distributed); 0/18 sealed; backtest 100% only 4/36; held-out first error median 4; silent wrong rate 76.3% |
| **First divergence** | At step 1–13; hidden state/conditional mechanism not observed; backtest fits sparse history |
| **Initial model** | 72 calls / 432 actions; code in JSONL |
| **Counterexample** | Held-out first errors; not shown to model in primary run |
| **Detected?** | Some in later turns via backtest/2 turns; not enough to repair |
| **Model revisions** | 2 turns per instance (72 total calls) |
| **Source** | `harness/generic_agent.py` (our bridge), `environments/worlds36.py`; upstream Schema has no generic equivalent |
| **Root cause** | Confirmed for bridge: insufficient probes/retries; single live hypothesis; model fails to explore hidden state/conditional branches. In extended 4 turns/32 actions, 4/7 dev solved but 0/3 sealed; exploration strategy not reliable |
| **Supporting evidence** | `results/summary.json`; `SCHEMA_UNFAMILIAR_WORLDS.md` |
| **Downstream** | No evidence for general automatic construction target; native ARC in-distribution success does not transfer automatically |
| **Potential solution** | Active experiment planner covering state-action graph, hidden-state detection, coverage-driven stopping, multi-turn budget scaling, held-out validation, model ensemble |

---

## F-09 — "No mismatch in continuation" does not mean correct model

| Field | Record |
|---|---|
| **ID / classification** | F-09 / evidence coverage limitation / false negative in falsification |
| **Environment / seed** | Bridge `software_systems-3` (sealed) |
| **Reproduction** | `python research/schema-eval/experiments/test_counterexample_repair.py software_systems-3`; held-out eval from `bridge_extended.jsonl` |
| **Expected** | If a model is wrong, a 200-step continuation from its learned state should expose a mismatch |
| **Actual** | No mismatch in 200 steps from post-history state; same model scores 0% on held-out random sequence from initial, first error at step 1 |
| **Source** | `counterexample_repair.jsonl` first record (`counterexample: null`); `bridge_extended.jsonl` |
| **Root cause** | Confirmed: model is overfit to reachable states/actions of its observed trajectory; random post-history exploration did not leave that distribution; held-out from initial does |
| **Downstream** | Absence of counterexamples in one continuation is not evidence of correctness; self-satisfied local testing can miss global errors |
| **Potential solution** | Multiple initial/reset states and diverse action coverage, adversarial state visitation, held-out suites, explicit coverage metrics before declaring verified |

---

## F-10 — Native DiG-bench / MazeBench reproduction blocked

| Field | Record |
|---|---|
| **ID / classification** | Evaluation blocked (external/OS requirements), not algorithmic failure |
| **Environment** | macOS arm64 host |
| **Reproduction** | `DIGBENCH_API_TOKEN` unset; `which bwrap` absent; `MAZEBENCH_ENGINE_ROOT` unset; README requirements |
| **Expected** | Reproduce DiG/Maze native benchmarks |
| **Actual** | Not run; resources unavailable within constraint (no new credentials/purchases; no Linux engine) |
| **Source** | `README.md`, `digbench/run.sh`, `mazebench/run.sbatch` |
| **Root cause** | Information/environment limitation |
| **Downstream** | Benchmark-wide claims not verified; reports mark blocked |
| **Potential solution** | Provision external token and Linux sandbox/engine in a separate authorized environment; run bounded seeded subsets |

---

## Root-cause summary

| Classification | Failures |
|---|---|
| Model/reasoning weakness (LLM) | F-01, F-07, F-08 in part |
| Architecture / capability gap | F-02, F-05, F-06, F-07, F-09 |
| Verification/circularity | F-01, F-02, F-07, F-09 |
| Security implementation defect | F-03, F-04 |
| Evaluation/environment limitation | F-06, F-08, F-10 |

Failures F-03/F-04 are independent of model intelligence and must be fixed before any broad deployment. F-01/F-07/F-09 are the deepest scientific lessons: Schema's harness produces executable hypotheses and catches mismatches, but it cannot by itself establish that a hypothesis is complete or correct beyond the evidence it has seen.
