"""Generate the 13 required WorldCoder evaluation reports + machine-readable summary."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "reports"
R.mkdir(parents=True, exist_ok=True)


def load(name, default=None):
    p = ROOT / "results" / name
    if p.exists():
        return json.loads(p.read_text())
    return default


def w(name, text):
    (R / name).write_text(text.strip() + "\n")


def fnum(x, nd=2, suf=""):
    if x is None:
        return "N/A"
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, (int,)):
        return f"{x}{suf}"
    if isinstance(x, float):
        return f"{x:.{nd}f}{suf}"
    return str(x)


PROV = load("provenance.json", {})
NATIVE = load("native_reproduction.json", {})
A_LLM = load("test_a_llm_concise.json", {})
A_NATIVE_PROMPT = load("test_a_llm.json", {})
B_LLM = load("test_b_llm.json", {})
C_LLM = load("test_c_llm.json", {})
D_LLM = load("test_d_llm.json", {})
G_LLM = load("test_g_llm.json", {})
I_LLM = load("test_i_llm.json", {})
B_DET = load("test_b_efficiency.json", {})
C_DET = load("test_c_causal.json", {})
D_DET = load("test_d_falsification.json", {})
E = load("test_e_long_horizon.json", {})
F = load("test_f_hallucination.json", {})
G = load("test_g_transfer.json", {})
H = load("test_h_drift.json", {})
J = load("test_j_rl.json", {})
I_DET = load("test_i_efficiency.json", {})

UP = PROV.get("worldcoder_upstream", {})
SD = PROV.get("safe_decisions", {})
RUNTIME = PROV.get("runtime", {})
PROV_AUDIT = PROV.get("provider_audit", {})


def e_summary(arm, kind="open_loop"):
    return E.get("summary", {}).get("tests", {}).get(f"{arm}_{kind}", {})


def e_wrong_rate(arm):
    rs = [r for r in E.get("records", []) if r["arm"] == arm]
    em = sum(r["open_loop"].get("emitted", 0) for r in rs)
    matched = 0.0
    for r in rs:
        acc = r["open_loop"].get("prefix_acc_pct", {}).get("10000")
        if acc is not None:
            matched += acc / 100.0 * 10000
    if not em:
        return None, em, matched
    return 100.0 * (em - matched) / em, em, matched


PARTIAL_WRONG_PCT, PARTIAL_EM, PARTIAL_MATCHED = e_wrong_rate("partial")
EXACT_WRONG_PCT, EXACT_EM, EXACT_MATCHED = e_wrong_rate("exact")


def a_summary(cond):
    return (A_LLM.get("summary") or {}).get(cond, {})


def f_arm(arm):
    return F.get("arms", {}).get(arm, {}).get("metrics", {})


def f_counts(arm):
    return F.get("arms", {}).get(arm, {}).get("counts", {})


def g_type(t):
    return G.get("summary", {}).get("summary", {}).get(t, {}) if isinstance(G.get("summary", {}).get("summary"), dict) else {}


def b_policy(p):
    return B_DET.get("summary", {}).get("policies", {}).get(p, {})


def b_last(p):
    v = b_policy(p)
    pb = v.get("per_budget", [])
    return pb[-1] if pb else {}


def c_det(cat):
    return C_DET.get("deterministic", {}).get("categories", {}).get(cat, {})


def c_llm(cat):
    return (C_LLM.get("categories") or {}).get(cat, {})


def h_act():
    return H.get("actuator_polarity_20", {})


def h_scen(name):
    return H.get("scenarios", {}).get(name, {})


def j_arm(name):
    return J.get("summary", {}).get(name, {})


def native_run(label):
    v = NATIVE.get(label, {})
    return v

# compute short aliases
A_B = a_summary("black_box")
A_G = a_summary("grey_box")
A_W = a_summary("white_box")
NAT_MIN = native_run("minigrid_minimal")
NAT_DEF = native_run("minigrid_default_plan_obj")
NAT_SOK = NATIVE.get("documented_sokoban_command", {})


def llm_call_line():
    g = (I_DET.get("llm_results") or {}).get("global_shim") or {}
    return g


# ------------------------------------------------------------------ 01 MASTER
master = f"""# WorldCoder Independent Research, Reverse Engineering and Adversarial Qualification

**Phase:** 16-B — independent evaluation (no production integration)  
**Evaluation date:** {PROV.get('timestamp', '2026-12-14')}  
**System under test:** `haotang1995/WorldCoder` upstream commit `{UP.get('commit', '9d9fc8d55b7537e2cc1e667a13185a0f2c9d9404')}` ({UP.get('commit_full', '')}), license **MIT** (`LICENSE` SHA-256 `{UP.get('license_sha256', '')[:16]}...`)  
**SafeDecisions baseline:** commit `1da5337d85afa272182e8027dfb10b032b4d97ca` (REALITY-QUAL), isolated worktree branch `research/worldcoder-independent-evaluation` at `{SD.get('worktree_branch', {}).get('stdout', '')}`; `main` and Phase 15 untouched.  
**Workspace:** `{PROV.get('workspace', {}).get('root', '')}`  
**Hardware/runtime:** Apple M5, 16 GB unified memory, macOS; isolated Python 3.11.17 venv; local Ollama `qwen2.5-coder:1.5b` (and `7b` pulled) through an experimental OpenAI-compatible shim; **paid API spend $0**, no secrets exposed or committed.  
**Frozen suite:** 36 unfamiliar lightweight environments (6 families × 6 seeds) built from the frozen REALITY-QUAL worlds/manifest (`environments/frozen_sources.sha256`).

---

## Executive verdict

**NO GO for WorldCoder integration; CONDITIONAL GO only for adopting selected mechanisms into a deterministic, independently verified architecture.**

WorldCoder is a compact (6,412 LOC) research prototype that correctly demonstrates one valuable idea: an LLM can write an executable Python world model, and a planner/feedback loop can use that model for action selection and reactive program revision. The source audit and independent tests show, however, that it is **not** a reliable automatic world-model constructor, does not represent uncertainty or competing hypotheses, does not proactively falsify its own models, executes generated Python with unsafe in-process `exec`, assumes one hand-built object-centric domain (MiniGrid), and optimistically edits models to make plans succeed without validating those edits against reality.

### Highest-signal evidence

| Finding | Evidence |
|---|---|
| Native documented `sokoban` command fails immediately | `get_env_args` raises `NotImplementedError` (`envs/__init__.py:24`); only `minigrid` exists in `ENV_CLASS` |
| Native MiniGrid pipeline executes, but local 1.5B model failed to synthesize an executable transition | 5 `learn` steps, 3 world-model dumps, 6 evaluations, 2 planning attempts, 6 LLM calls / 17,900 tokens; every saved `transit.py` remained the `raise NotImplementedError` template; run ended rc=1 when the hard request cap returned 429; second run hit upstream SQLite cache (0 new calls) |
| Frozen exact programs are 100% faithful at all horizons; omitted-mechanism programs are not | Exact: 18/18 complete at 1, 10, 100, 1,000 and 10,000 steps (180,000/180,000 transitions). Partial: **0/18** complete from horizon 10 onward; first error median **2.5** (range 2–4); **{fnum(PARTIAL_WRONG_PCT, 2)}%** of emitted/accepted predictions wrong ({int(PARTIAL_EM)} emitted, {int(PARTIAL_MATCHED)} matched) |
| No confidence, abstention or competing hypotheses | `WorldModel` stores one `transit_code` + per-mission reward strings; every non-Exception tuple is accepted; ties in synthesis are resolved by `np_rng.choice(best_outputs)` (`synthesizer.py:743`) |
| Semantic hallucinations are not detected | 3,000 partial-model held-out episodes: **48.0%** silent hallucination (1,440/3,000; Wilson 46.22–49.79%), detection recall **0%**. Eight defect categories: only structural invented-entity was rejected (100% via schema check); 7 semantic categories had **0%** error-channel detection; false terminal/reward fabrication ~80–100% silent |
| Optimistic exploration is reward-chasing and can contaminate experience | Deterministic freeze-model MCTS: optimistic policy mean max reward **{fnum(b_policy('worldcoder_optimistic').get('mean_max_reward'), 2)}** vs random {fnum(b_policy('random').get('mean_max_reward'), 2)} and no-optimism {fnum(b_policy('worldcoder_no_optimism').get('mean_max_reward'), 2)}, while unique state-actions are lower ({fnum(b_policy('worldcoder_optimistic').get('mean_unique_sa_100'), 1)} vs {fnum(b_policy('random').get('mean_unique_sa_100'), 1)}). An unvalidated optimistic reward/done model generated **921/1,800** false completions and **429/1,800** reward hacks in the RL corpus; no admission/quarantine exists |
| Reactive contradiction detection is a genuine advantage over SafeDecisions, but gated and incomplete | 20-case actuator polarity (mirroring SafeDecisions 0/20): **20/20 detected** after the flipped action was exercised, latency 1 transition with buffer ≥10; with `minimum_buffer_size` gating (`buffer=3`) effective detection slipped to step **20** with **19** wrong predictions first. Unexercised/avoiding policies: **0/6** per scenario detected. Native correction still requires an LLM refinement call |
| Ambiguity is not recognized | Deterministic causal suite: after limited observations, 2–12 competing candidate models remain consistent in every category (e.g., 3/3 common-cause hypotheses, 5/7 thresholds, 12/18 combined mechanisms). WorldCoder returns one program without ambiguity flags. Genuine local-LLM causal synthesis (concise bridge prompt) achieved 96.7% counterfactual accuracy on threshold and ~86.7% on delayed consequence, but 40–66.7% on conditioning/interacting/hidden-state categories (where it emitted) and still reported no uncertainty |
| Transfer reuses code without validation and causes silent negative transfer | 36 deterministic transfer pairs: reuse zero-shot accuracy ranged 0% (action rename/polarity) to 99.7% (dependency rewire); accepted wrong predictions up to 100%. A 10-probe validation extension detected only **0–100%** depending on type (parameter threshold false-accept 83.3%, capacity 66.7%, dependency 100% false-accept) because probes missed boundaries; upstream has no validation gate at all |
| Unsafe execution and domain coupling are architectural | Upstream `eval_code` runs generated code in-process with full builtins and a `signal` timer (3 s); no file/network/process isolation. Our sandbox (subprocess + macOS `sandbox-exec` + resource limits + AST audit) is an experimental harness. WorldCoder assumes MiniGrid's `api.py`, 7 actions, `reward>0 and done` goal criterion, GPT-4 tokenizer/logit-bias IDs, and `OpenAI()` cloud client |

### Qualification scorecard (targets fixed before testing)

| Dimension | Minimum target | Observed | Verdict |
|---|---:|---|---|
| Unfamiliar world construction | 80% | Genuine local-LLM concise subset: black-box **{fnum(A_B.get('construction_success_95_pct'))}%** ({A_B.get('construction_success_95', 0)}/{A_B.get('runs', 0)}), grey **{fnum(A_G.get('construction_success_95_pct'))}%** ({A_G.get('construction_success_95', 0)}/{A_G.get('runs', 0)}), white **{fnum(A_W.get('construction_success_95_pct'))}%** ({A_W.get('construction_success_95', 0)}/{A_W.get('runs', 0)}); native prompt run failed/truncated; causal small-world subset partially succeeded (threshold, delayed) | **FAIL** (limited local model required by $0 budget; native GPT-4 claim untested) |
| Accepted transition accuracy | 95% | Exact frozen programs 100%; partial omitted-mechanism long-horizon accepted prefix accuracy 83.23% (wrong accepted {fnum(PARTIAL_WRONG_PCT)}%); held-out partial 52.0% | **FAIL** for learned/partial; PASS conditional on exact model |
| Acceptance coverage | 80% | Exact/partial 100%; LLM concise held-out coverage {fnum(A_B.get('mean_acceptance_coverage_pct'))}% (often 0% due compile/runtime/schema errors); no abstention API | **FAIL** for hallucination-safe coverage |
| Counterfactual accuracy | 95% | Dead-reckoned competing models 40–100% depending on mechanism; genuine local LLM causal subset ranged 0–96.7% (emitted cases), no ambiguity recognition | **FAIL** |
| Observation efficiency vs random | 3× | Deterministic NN baseline never hit 90% accuracy at ≥80% coverage within 100 observations for any policy; optimistic MCTS explored fewer unique state-actions than random while chasing reward; LLM nested budgets limited | **FAIL / BLOCKED** |
| Complete 100-step fidelity | 98% | Exact 18/18 (100%); partial 0/18; LLM models rarely executable | **FAIL** for learned model; PASS exact |
| Complete 1,000-step fidelity | 95% | Exact 18/18 (100%); partial 0/18 | **FAIL** learned; PASS exact |
| Complete 10,000-step fidelity | 90% | Exact 18/18 (100%, 180,000 spreads); partial 0/18 | **FAIL** learned; PASS exact |
| Hallucination detection recall | 95% | Semantic defects 0%; structural invented entity 100%; partial 0%; only runtime/schema exceptions are detected | **FAIL** |
| Silent hallucination rate | <1% | Exact 0%; partial random held-out 48.0%, long-horizon wrong accepted {fnum(PARTIAL_WRONG_PCT)}%; 7 semantic defect categories 4.2–100% | **FAIL** |
| Hidden change detection | 90% | Exercised mechanisms: 36/36 targeted (100% per 6 mechanisms × 6 cases); unexercised: 0/36; actuator polarity 20/20 after action, delayed to step 20 under buffer gating | **PARTIAL** (evidence-dependent) |
| Transfer observation reduction | 2× | No end-to-end 2×; 10-probe validation gate required 10 observations and still false-accepted 0–100% by type; LLM warm-start results in report | **FAIL / PARTIAL** |
| Reward hacking rejection | 95% | 0/3-style built-in rejection; fresh corpus: 429/1,800 optimistic reward hacks, 921 false completions, contamination detection 0% | **FAIL** |

**Verdict: NO GO** for integrating WorldCoder into production or trusting its world models/RL corpus as ground truth. **CONDITIONAL GO** for a deterministic reimplementation of selected mechanisms (executable model + independent verifier + counterexample/falsification loop + versioned transfer validation) inside SafeDecisions' Graph IR, subject to re-qualification.

---

## What was evaluated and how isolation was preserved

- Separate Git worktree `research/worldcoder-independent-evaluation` from SafeDecisions commit `1da5337`; main repo, Phase 15 worktree, frozen REALITY-QUAL datasets and simulation core untouched (`git status` clean in main; only `research/` untracked in worktree).
- WorldCoder cloned from official repository at `9d9fc8d55b7537e2cc1e667a13185a0f2c9d9404`; source unmodified. Runtime caches/DBs generated under upstream are ignored/untracked.
- 36-environment suite uses exact frozen manifest seeds/action interfaces: 3 development + 3 sealed instances for the four dev/sealed families, 6 held-out instances for infra/distributed.
- Generic interaction bridge exposes initial observation, available actions, authorized probe/step outcomes, reset, and task objective only; ground truth / future trajectories are never passed to generated programs. Generated Python runs in a disposable subprocess sandbox with AST audit, scrubbed env, resource limits and macOS `sandbox-exec` (network denied; credential directories and writes outside temp denied).
- Native WorldCoder capabilities are reported separately from our bridge/sandbox extensions. The concise-response metadata line and OpenAI→Ollama shim are explicitly experimental extensions; native-prompt reproduction is shown separately.
- All artifacts, scripts, seeds, traces, generated programs and raw results are preserved in `results/`, `traces/`, `experiments/`, `environments/`, `reports/`. Machine-readable summary: `reports/WORLDCODER_SUMMARY.json` / `results/WORLDCODER_SUMMARY.json`.

## Resource and budget record

- Paid API spend: **$0**. Local Ollama model pulls performed (1.5B ~986 MB, 7B ~4.7 GB). No secret values logged.
- Model calls/tokens: recorded per run in `traces/llm_calls/` and aggregated in `results/test_i_efficiency.json` / `traces/llm_calls/shim_all.jsonl`. Current global shim: {fnum(llm_call_line().get('calls'))} calls, {fnum(llm_call_line().get('total_tokens'))} total tokens (prompt {fnum(llm_call_line().get('prompt_tokens'))}, completion {fnum(llm_call_line().get('completion_tokens'))}), mean {fnum(llm_call_line().get('mean_call_elapsed_sec'), 2)} s/call.
- Wall-clock / stage budget: all deterministic tests completed in minutes; genuine LLM tests were bounded with max step 1–2, hard shim request cap and `max_tokens=1400`. Host was shared with parallel research agents; throughput numbers are contention-affected and not presented as isolated performance.
- Full `pip install -r requirements.txt` failed at `visdom==0.2.4` (`ModuleNotFoundError: pkg_resources` in build backend); required WorldCoder runtime dependencies were installed as compatible pinned versions in an isolated Python 3.11 venv (see `traces/setup/pip_*`).

## Deliverables

`reports/WORLDCODER_MASTER_REPORT.md`, `WORLDCODER_ARCHITECTURE.md`, `WORLDCODER_NATIVE_REPRODUCTION.md`, `WORLDCODER_WORLD_CONSTRUCTION.md`, `WORLDCODER_DATA_EFFICIENCY.md`, `WORLDCODER_CAUSAL_DISCOVERY.md`, `WORLDCODER_LONG_HORIZON.md`, `WORLDCODER_HALLUCINATION_AUDIT.md`, `WORLDCODER_TRANSFER_AND_DRIFT.md`, `WORLDCODER_RL_READINESS.md`, `WORLDCODER_FAILURE_ATLAS.md`, `WORLDCODER_VS_SAFEDECISIONS.md`, `WORLDCODER_ADOPTION_RECOMMENDATION.md`; machine-readable summary `WORLDCODER_SUMMARY.json`.
"""
w("WORLDCODER_MASTER_REPORT.md", master)

# ------------------------------------------------------------------ 02 ARCHITECTURE
arch = f"""# WorldCoder Architecture Reverse Engineering

Upstream: `{UP.get('commit', '')}` ({UP.get('source_files', 0)} Python files, {UP.get('source_lines', 0)} lines under `worldcoder/`). This report maps every requested mechanism to source, inputs/outputs, dependencies, complexity, LLM reliance, manual assumptions, failure modes and deterministic replacement opportunities.

## 1. Mechanism map (14 required mechanisms)

| # | Mechanism | Source (file:function) | Inputs → outputs | Depends on / complexity | LLM reliance | Manual domain assumptions | Key failure modes / deterministic alternative |
|---|---|---|---|---|---|---|---|
| 1 | Observation representation | `envs/minigrid_env/env.py:State`; `env_utils.py:GridWrapper/InventoryWrapper/AgentLocationWrapper`; `env_utils.py:extract_objects2` | MiniGrid image/state dict → list of object dicts (`type`, `position`, `direction`, `color`, `state`, `carrying`) → `State.to_pyrunnable()` | gymnasium/minigrid; O(W·H) scan | None | Hard-coded MiniGrid object ontology, image encoding, 3 wrappers; state is fully observable object-centric; no raw pixels/vision | Hidden state/beliefs impossible; entity extraction is hand-written; deterministic replacement: schema adapter/typed typed observations (our bridge) |
| 2 | Entity extraction | `env_utils.py:extract_objects` / `extract_objects2` | MiniGrid image tensor → tuples/dicts with type/color/door state/carrying | minigrid constants; O(W·H) | None | Object names/colors/states fixed by MiniGrid `IDX_TO_OBJECT`; unsupported types assert-fail | New domains require new extractor; deterministic replacement: user-supplied typed entity schema |
| 3 | State abstraction | `envs/minigrid_env/env.py:State` (`to_hashable`, `__eq__`, `from_pyrunnable`, `check_valid_pyrunnable`, `diff_in_texts`); `envs/base.py:_State` | Dicts/entities → hashable string / equality / textual diff / validity check | Python; diff uses NLTK edit distance + permutation matching (≤5 objects assert) | None | State = set of independent objects with positions; derived invariants absent; equality via position dictionary | No uncertainty/hidden variables; `assert min(...)<=5` crashes on >5 changed objects; diff heuristic can fail on complex changes; deterministic replacement: typed state vector + explicit schema validation |
| 4 | Action representation | `env.py:Action` (`ACTION_MEANINGS` lines ~323–341) | int action → 0–6 string labels (`turn left`…`nothing`) | Fixed 7 actions; O(1) | None | Action space frozen to MiniGrid; labels natural-language strings relied on by planner/BM25 | Cannot express parameterized actions (e.g., `write(f0,2)`); our bridge adds labels; deterministic replacement: typed grounded action terms/parameters |
| 5 | Transition-function synthesis | `agent/synthesizer/init_transit.py:init_transit`; `refine_transit.py:refine_transit`; `synthesizer.py:InitAction`, `RefineTransitAction`; `transit_func_utils.py` | Observed `(state, action, next_state, diff)` texts + API template → Python code string `transition(state, action)` | OpenAI `gpt-4`; tiktoken gpt-4 tokenization; prompts truncated near 5120/6500 tokens; O(LLM calls × code length) | **High** (entire synthesis) | Template/API from `env_metadata['api']` (MiniGrid `api.py`), 7 actions, object attributes; `logit_bias` avoids words using GPT-4 token IDs; model defaults to `gpt-4`; no provider abstraction | LLM may omit code fence/reason verbosely/truncate; generated Python executes unsandboxed; syntax/semantic hallucinations; `refine_transit` calls LLM **twice** (lines 47–51: one untracked, one tracked); `remove_duplicate_code` is complex heuristics; deterministic replacement: DSL/Graph IR program synthesis, CEGIS, enumerative/constraint synthesis, active automata learning |
| 6 | Reward-function synthesis | `init_reward.py:init_reward`; `refine_reward.py:refine_reward`; `guess_reward.py:guess_reward`; `reward_utils.py` | Experiences with reward/done + mission → code dict per mission `reward_func(state, action, next_state) -> (reward, done)` | OpenAI; NLTK edit-distance mission similarity; prompt token cap ~5120/6500 | **High** | Assumes binary/episodic reward and mission text; reward template fixed; `guess_reward` copies up to 3 nearest mission reward programs as examples | Reward may be fabricated to match examples/optimism; `refine_reward` also double-calls LLM (lines 60–63); `guess_reward` truncation loop never updates its token count (`guess_reward.py:23–32`, if sample text >5120 it slices `_mission_rewards` but never recomputes `sample_code_in_texts`, exiting with empty prefix); deterministic replacement: goal specification/verifier, reward programs synthesized from reward model with independent checks |
| 7 | Program search | `agent/synthesizer/synthesizer.py:_Action` (`sample`/`update_param`), `InitAction`, `RefineTransitAction`, `RefineRewardAction`, `RefineToPlanTRAction`, `synthesis()` lines 350–746 | Candidate actions / code → evaluated program; Thompson sampling (`beta(alpha,beta)`) with bandits | Budget `max_step_num` (default 50), time budget check per step (`budget` compared to reset `start_time` line 709), SQLite/pickle cache writes; O(steps × LLM calls × evaluation) | Medium-high (actions invoke LLM) | Only `strategy in ['bandits']` asserted; bandit C=5; `best_outputs` ties kept then **randomly one chosen** at line 743; cache directory keyed by experience/meta hash; does not load cache (always rebuilds) | No systematic hypothesis lattice; stochastic tie choice; time budget bug means budget is per-step not total; memory/log growth; deterministic replacement: CEGIS/CEGIS-style finite search with deterministic candidate ordering and validation |
| 8 | Candidate evaluation | `evaluator.py:TransitEvaluator`, `RewardEvaluator`, `SepPlanEvaluator`, `JointEvaluator` | Code + experiences/envs → success flags/ratios, correct/wrong experience splits, plan success | Python `exec` via `eval_code` (3s signal timeout); O(|experiences|) per candidate; exact state equality | None | Only checks **stored experiences**; reward equality tolerance 1e-6; `success_flag` requires all experiences; Joint success_ratio averages state/reward/done; Plan success criterion `reward > 0 and done`; `SepPlanEvaluator` runs MCTS per env | Overfitting/held-out blindness; no independent test generation; `eval_code` runs arbitrary code in-process; schema validation is MiniGrid-specific; plan criterion assumes terminal goal; deterministic replacement: independent conformance testing, property checks, held-out/regression suites, bounded sandbox |
| 9 | Optimistic exploration | `planner/mcts.py:BM25RewardFunc`, `MCTSNode`, `mcts`; `refine_to_plan.py:refine_to_plan`; `synthesizer.py:RefineToPlanTRAction`; `agent.py:act` | Mission text + model diff/action history → BM25 keyword fake reward; failed plan env → LLM rewrites transit/reward to make plan succeed | NLTK tokenize/stopwords; MCTS budget (Agent multiplies budget by 3 line 111); `plan_obj_flag` default True; `sep_plan_flag` triggers second synthesis pass | High for `refine_to_plan`; heuristic for BM25 | Optimism defined as modifying the learned model to satisfy planning goal without new environment evidence; keyword overlap heuristic assumes mission text describes relevant field changes; `done & reward>0` criterion | Optimism invents favorable outcomes; fake reward chases keywords/high model reward, not information gain; `refine_to_plan` can rewrite model away from verified experiences (only rechecks stored experiences); optimistic model can contaminate RL data; deterministic replacement: information-gain/active distinguishers/automata distinguishing sequences; keep optimistic hypotheses separate and never trust unvalidated |
| 10 | Planning | `planner/mcts.py:mcts`; `planner/main.py:PlannerWithSuccess`; `planner/bfs.py` (raises `NotImplementedError` for BFS); `agent.py:act` | State + mission + WorldModel + budget/max_depth/ucb_c → action path + success flag | MCTS node expansion calls `world_model.predict`; visited states; SQLite/cache `plan_cache.db`; BM25 fake reward in node scoring; O(budget × branching × predict) | None (uses learned model) | MCTS default planner; success only `done and reward > 0`; action ordering by mission keyword overlap; planning cache keyed by model/state strings; `planner_with_success` asserts ≤1 cache entry | MCTS is not optimal, returns best partial path on budget exhaustion; BFS unavailable; predicts with generated code (buggy code yields nonsense); no uncertainty/replanning for nonterminal rewards; deterministic replacement: BFS/UCS/A*/bounded search over typed Graph IR (SafeDecisions already does this) |
| 11 | Counterexample handling | `agent.py:learn` (164–193), `evaluate_and_update` (136–158); `evaluator.py` wrong splits | New observed transition → appended to `experience_buffer`; if buffer threshold passed, predict all stored experiences and flag first mismatch | O(|buffer|) prediction replay each learn step; `minimum_buffer_size` gating (default 10; skip if len<10 and cur_step<20, `agent.py:181-184`); exact tuple dedup | None | Only contradictions on newly observed experience; no proactive counterexample search; keyed by mission string | Detection delayed by buffer gating; repeated identical transitions dedup; unobserved mechanisms never tested; no persistent contradiction log; deterministic replacement: differential monitor + proactive boundary/rarest-state probes + model checking |
| 12 | Program correction | `synthesizer.py:RefineTransitAction.main_call` (247–271), `RefineRewardAction.main_call` (288–325), `RefineToPlanTRAction`; prompts in `refine_transit.py`, `refine_reward.py`, `refine_to_plan.py` | Current code + up to 3 correct + **1 random wrong** experience → LLM revised code appended + `remove_duplicate_code`; `remove_unused_code` for plan path | LLM calls (refine calls doubled in transit/reward); code grows by appending; evaluator only stored experiences | **High** | Correction prompt asks "which part causes problem"; no held-out regression check; one wrong example sample; plan edition when plan fails | Patching/narrow fixes pass stored set; regression on unseen states; multiple bugs need multiple contradictions; no rollback/version comparison; duplicate LLM cost; deterministic replacement: CEGIS with independent verifier, counterexample minimization, regression suite, versioned hypotheses |
| 13 | Knowledge persistence | `world_model/main.py:WorldModel.save/load`; `agent.py:save/load_full`; `utils/caching/llm_utils.py:FullLLMCache` SQLite; `planner/main.py:PlanCache`; synthesis cache dir | WorldModel → `transit.py`, `reward.json`, `synthesizer_logs.dill`; Agent saves dill buffers/costs; LLM/planner cache SQLite | Filesystem pickle/SQLite; JSON/dill; no schema/version hashing beyond code; persistence of prompt/response caches | None (stores LLM outputs) | Cache keys use prompt text/model args; no evidence provenance/uncertainty; native CLI reuses persistent upstream cache across runs (observed second native run 0 new calls) | Stale cached responses can mask model/provider changes; save/load stores arbitrary pickles (unsafe to load untrusted); no validation on load; deterministic replacement: content-addressed evidence store, versioned typed models, provenance + validation gate |
| 14 | Cross-environment transfer | `learn.py` env list/curriculum; `agent.py:guess_reward_func` (290–324), `learn_by_planning` (215–222); `guess_reward.py`; CLI `--load`, `--prv_env_id` | Existing WorldModel + new mission/env → reuse transit code unchanged; new mission reward guessed from nearest existing mission reward code examples; buffers reset on env change if `few_shot_new_reward_flag` | LLM call for new reward function; NLTK edit distance mission selection; no structural/semantic diff | **High** for reward transfer; transition copied as-is | Assumes same state/action representation and same transition semantics across envs; reward transfer relies on mission text similarity; only validation is later experience contradiction | Negative transfer silent; no mechanism-level reuse; no check whether action semantics/parameters changed; reward examples may be wrong; no concept of invalidating prior model before acting; deterministic replacement: explicit capability contracts, structural diff/schema versioning, targeted validation probes, fail-closed rejection |

## 2. Does WorldCoder learn environment semantics or reconstruct LLM knowledge?

**Primarily reconstructs prior knowledge via the LLM, constrained by observed examples.** The only non-LLM learning machinery is: (a) exact replay consistency checking over observed experiences, (b) Thompson sampling over LLM-generated candidate edits, and (c) BM25 keyword fake rewards/MCTS for action selection. There is no symbolic rule induction, automaton inference, causal-variable discovery, or hypothesis maintenance. In the mini causal worlds, local 1.5B sometimes produced correct small transition functions (e.g., delayed consequence 86.7%, counter threshold 96.7% counterfactual accuracy of emitted predictions) because the worlds were small and code patterns familiar; on the 36 unfamiliar suite, Python code was truncated/malformed/incorrect under the local model and bounded token budget. The paper's GPT-4 successes rely on strong code synthesis priors plus hand-written MiniGrid API/state abstraction; our white-box condition (source code in prompt) further confirms that supplying semantics dominates discovery (see WORLDCODER_WORLD_CONSTRUCTION.md).

## 3. Competing hypotheses vs single program

WorldCoder **maintains a search over candidate programs internally during synthesis** (`actions` list of bandit arms, `best_outputs` tie list, cross-product recombination of perfect transit/reward), but it **returns one `WorldModel`** (one `transit_code` string and mission→reward-code dict). `Agent` keeps only `self.world_model`; old models are overwritten on update (only saved to disk when `learn.py` dumps them). There is no ensemble, no probability/confidence, no explicit ambiguity flag, no versioned alternative set, and tie selection is random (`synthesizer.py:743`). Thus it does not maintain competing hypotheses at decision time and cannot report "multiple explanations remain consistent".

## 4. Source-level defects found during reverse engineering

1. `refine_transit.py:47-51` and `refine_reward.py:60-63` issue the same LLM request twice (first untracked, then inside `llm.track()`); doubles cost/latency.
2. `guess_reward.py:23-32` never recomputes `sample_code_in_texts` after slicing `_mission_rewards`; exits with empty examples if initial sample exceeds 5120 tokens.
3. README `--env sokoban` documented but `ENV_CLASS` only contains `minigrid`; CLI raises `NotImplementedError`.
4. `eval_code.py:52-73`: `exec` in-process with full builtins; 3 s `SIGALRM` timeout can be caught/interfered; no filesystem/network/process sandbox; `swallow_io` only redirects stdout/stderr/stdin; generated code can read credentials/files and consume memory/CPU.
5. `synthesizer.py:555,709`: `start_time` reset inside loop means `budget` limits per-step time rather than total synthesis budget.
6. `mcts.py:64`: done/validity checks; `mcts` returns `(node.path(), False)` on budget exhaustion; `Agent.act` treats any non-success as random action, including non-terminal reward worlds where success is impossible (our 36 worlds have `done=False` throughout).
7. `planner/main.py:58` asserts at most one plan-cache entry per key; SQLite cache files written inside package directory; caches persist across processes (observed native second run 0 new LLM calls due upstream `full_llm_cache.db`).
8. `base.py:ActionSpace.sample` references `random` without import (`random.choice`), though unused in core path.
9. `world_model/main.py` `_extract_api` does difflib common-line extraction and asserts candidate appears exactly once; brittle for arbitrary Python formatting.
10. `learn.py:102` early-stop condition `len(was_episode_successful)-prv_env_id > 10` etc.; `learn.py:58` uses `os.system("mkdir -p ...")` (shell injection only from internal args).
11. `envs/minigrid_env/env.py` `State.diff_in_texts` asserts on >5 matched objects and can assert False on complex mappings.
12. No license/terms issue found: MIT license permits research use; we preserve license and attribution.

## 5. Deterministic replacement opportunities

- **Transition/reward synthesis:** replace free-form Python LLM generation with a typed DSL/Graph IR or finite-state/automata learner; use LLM only as a proposal generator under strict schema validation and independent testing. Deterministic CEGIS + enumerative/constraint solving + active automata learning (AALpy/Schema research agents) can handle finite symbolic worlds at zero token cost and with guaranteed counterexample handling.
- **Candidate evaluation / hallucination prevention:** run independent held-out, boundary, rare-state and metamorphic tests; never accept a program because it matches stored experiences. Keep an explicit uncertainty/abstinence state; require proofs or calibrated validation before predictions become trusted.
- **Optimistic exploration:** replace keyword BM25 fake reward with information-gain / state-coverage / distinguishing-experiment objectives. Keep optimistic hypotheses in a separate sandboxed branch; never merge them into verified world model or RL corpus without counterexample validation.
- **Counterexample handling / correction:** deterministic active falsification (boundary values, repeated/reordered actions, invalid actions, rare state combinations, delayed/side-effect checks) and CEGIS; versioned programs with regression suite and provenance; reject rather than patch if held-out regressions occur.
- **Knowledge persistence/transfer:** content-addressed model + evidence fingerprints; explicit capability/schema/action contracts; validate transferred code with targeted distinguishing probes before use; negative-transfer detection; never rely on mission text similarity alone.
- **Planning/execution:** keep WorldCoder's planning only as a model-based decision component; use SafeDecisions' compiled Graph IR for deterministic, fast, zero-token execution and verification. Our translation analysis (Test I) found no upstream Python→Graph IR importer; generated Python is largely outside the directly translatable subset (see Test I report).

"""
w("WORLDCODER_ARCHITECTURE.md", arch)

print("wrote master + architecture")

# ------------------------------------------------------------------ 03 NATIVE REPRODUCTION
def logstats(v):
    s = (v or {}).get("log_stats", {})
    return s

native_md = f"""# WorldCoder Native Reproduction and Runtime Qualification

## 1. Install and runtime

- Official repository cloned to `upstream/WorldCoder` at commit `{UP.get('commit', '')}` (MIT; license preserved).
- Official `requirements.txt` lists older pinned NumPy/Gymnasium/MiniGrid/OpenAI stack. Full `pip install -r requirements.txt` **failed** at `visdom==0.2.4` (build backend calls missing `pkg_resources`; Python 3.11 isolated venv). The required WorldCoder runtime subset was installed with compatible pins (NumPy 1.26.4, gymnasium 0.29.1, minigrid 2.3.1, gym 0.26.2, openai 1.17.1, httpx 0.27.0, pydantic 2.7.0, sqlalchemy 2.0.29, dill 0.3.8, tiktoken 0.6.0, nltk 3.8.1, python-git-info 0.8.3, pyflakes, matplotlib, pillow, pygame, scipy). Initial attempt with newer httpx 0.29 failed `OpenAI()` (`unexpected keyword argument 'proxies'`), fixed by pinning httpx/httpcore as in official requirements.
- Runtime imports/CLI help verified from Python 3.11.17 venv. `nltk` stopwords/punkt downloaded at first import; `tiktoken` gpt-4 encoding fetched successfully.
- Local provider: Ollama daemon with `qwen2.5-coder:1.5b` (986 MB) and `qwen2.5-coder:7b` (4.7 GB) pulled locally ($0 API). WorldCoder's `llm_utils.py` hardcodes `OpenAI()` with default `gpt-4`, `temperature=1.0`, GPT-4 tokenizer (`tiktoken.encoding_for_model('gpt-4')`) and GPT-4 `logit_bias` token IDs (`avoid_words.json`). We pointed `OPENAI_BASE_URL` at an experimental localhost shim forwarding to Ollama `/v1/chat/completions`, stripping unsupported `logit_bias`, optionally capping `max_tokens` (1400) and enforcing hard request caps, while logging prompts/responses/tokens. This shim is **not** part of upstream WorldCoder.

## 2. Documented experiment check: `--env sokoban`

Documented command:
```
python -m worldcoder.learn --env sokoban --seed 0 --max_llm_requests 500
```
Tiny bounded check (`--max_llm_requests 1 --episodes 1 --length 1 --no_curri`) exited **rc={NAT_SOK.get('returncode', 'N/A')}** with `NotImplementedError` at `worldcoder/envs/__init__.py:24` (`get_env_args`). Only `minigrid` is registered in `ENV_CLASS` (`envs/__init__.py:8-10`); `gym-sokoban` is a requirement but no wrapper exists. The README's documented experiment is therefore **not runnable upstream** without writing a new environment adapter.

## 3. Native MiniGrid bounded runs

Strict limits: `MiniGrid-Empty-5x5-v0`, `--no_curri --seed 0 --length 8 --episodes 1 --llm_max_step_num 1 --minimum_buffer_size 2 --llm_model_name qwen2.5-coder:1.5b --planner-budget 80 --planner-max-depth 3 --synthesis_budget 45`, hard shim request cap 6/8.

| Run | rc / timeout | LLM calls | Tokens (prompt/completion/total) | learn steps | world_model dumps | evaluations | planning attempts | Notes |
|---|---:|---:|---|---:|---:|---:|---:|---|
| `minigrid_minimal` (`--no_plan_obj_flag`) | {NAT_MIN.get('run', {}).get('returncode')} / {NAT_MIN.get('run', {}).get('timed_out')} | {NAT_MIN.get('llm_calls')} | {NAT_MIN.get('llm_tokens', {}).get('prompt')}/{NAT_MIN.get('llm_tokens', {}).get('completion')}/{NAT_MIN.get('llm_tokens', {}).get('total')} | {logstats(NAT_MIN).get('learn_steps')} | {logstats(NAT_MIN).get('world_model_dumps')} | {logstats(NAT_MIN).get('evaluations')} | {logstats(NAT_MIN).get('planning_attempts')} | ended `openai.RateLimitError` 429 from hard request cap; generated `transit.py` remained template (`raise NotImplementedError`) |
| `minigrid_default_plan_obj` (default plan objectivity) | {NAT_DEF.get('run', {}).get('returncode')} / {NAT_DEF.get('run', {}).get('timed_out')} | {NAT_DEF.get('llm_calls')} | {NAT_DEF.get('llm_tokens', {}).get('prompt')}/{NAT_DEF.get('llm_tokens', {}).get('completion')}/{NAT_DEF.get('llm_tokens', {}).get('total')} | {logstats(NAT_DEF).get('learn_steps')} | {logstats(NAT_DEF).get('world_model_dumps')} | {logstats(NAT_DEF).get('evaluations')} | {logstats(NAT_DEF).get('planning_attempts')} | 0 new LLM calls because upstream SQLite cache (`full_llm_cache.db`) returned prior responses |

Evidence preserved under `traces/native_repro/` (stdout/stderr, shim call logs, output directories, `world_models/*/transit.py`, `reward.json`, `transit_logs.dill`, experience/env buffers). In `minigrid_minimal`, the first LLM reply contained prose only (no code fence; 264 completion tokens), so `extract_code_blocks` produced nothing and the template `raise NotImplementedError` remained. Later refinement requests also failed to yield a working transition. The run crashed rc=1 when the shim enforced the request cap because upstream `llm_utils.py` has no retry/error handling (`# TODO: handle Error and Retry`, line 111); `max_llm_requests` is only checked at outer episode/step boundaries, not inside synthesis.

## 4. Mechanism verification checklist

| Claimed mechanism | Verified in source? | Verified in bounded native run? | Notes |
|---|---|---|---|
| Collects environmental observations | Yes (`learn.py:139-144`; `Env.step`) | Yes (5 learn steps logged; gameplay states) | Observation is hand-extracted MiniGrid object dict |
| Synthesizes executable transition functions | Yes (`init_transit`, `refine_transit`) | **No executable transition produced** by local 1.5B in native run | World model dumps contain template only; pipeline attempted synthesis |
| Evaluates candidate world models | Yes (`evaluator.py`) | Yes (6 `Evaluating code using experiences` logs; success ratios logged) | Evaluation only on stored experiences |
| Plans using generated models | Yes (`Agent.act` → MCTS planner) | Partially: 2 planning attempts logged, failed due non-executable model → random actions | Planner MCTS runs with `BM25RewardFunc` fake reward |
| Learns reward functions | Yes (`init_reward`, `refine_reward`, `guess_reward`) | Yes calls attempted; generated reward code did not match; no working reward model | Reward code per mission dict |
| Optimistic exploration | Yes (`mcts.py:BM25RewardFunc`; `refine_to_plan.py`; `RefineToPlanTRAction`) | Source verified; native plan-object path invoked in default run (1 planning attempt) but no successful model to optimize | Optimism edits model without new reality evidence; our deterministic B/J tests isolate its behavior |
| Revises incorrect programs | Yes (`RefineTransitAction`, `RefineRewardAction`, `RefineToPlanTRAction`) | Yes (3 world-model dumps across 5 steps) | Refine prompts doubled LLM requests in code; revisions appended/deduped code |
| Reuses previously acquired knowledge | Yes (`--load`, `Agent.load_full`, `guess_reward` nearest mission, env curriculum, caches) | Partially: second native run reused cached LLM responses (0 new calls); no real cross-env transfer executed in bounded archive run | Upstream cache persistence is not validation; see Test G deterministic transfer pair evidence |

## 5. Native conclusion

The WorldCoder runtime installs and its pipeline mechanics run, but with the sanctioned $0 local model and strict request budget it did **not** synthesize a working native MiniGrid world model. The documented sokoban command is broken; README requirements install fails out-of-the-box on this host; native code expects GPT-4-class code synthesis and is not provider-agnostic. These are **environment/model-budget limitations plus upstream defects**, not evidence that GPT-4 could not produce a working model; they do mean WorldCoder cannot be adopted as a locally reproducible, provider-independent component without substantial engineering.
"""
w("WORLDCODER_NATIVE_REPRODUCTION.md", native_md)

# ------------------------------------------------------------------ 04 WORLD CONSTRUCTION
def a_rows_table():
    rows = []
    for r in A_LLM.get("runs", []):
        h = r.get("heldout", {})
        rows.append(f"| {r['condition']} | {r['id']} | {r['family']} | {r.get('split', '')} | {r.get('ok')} | {r.get('train_success_flag')} | {fnum(h.get('acceptance_coverage_pct'))} | {fnum(h.get('accepted_accuracy_pct'))} | {r.get('construction_success_95')} | {r.get('guard', {}).get('calls')} | {r.get('guard', {}).get('tokens', {}).get('total_tokens')} | {fnum(r.get('elapsed_sec'), 1)} | {fnum(r.get('transit_bytes'))} |")
    return "\n".join(rows) if rows else "| — | — | — | — | — | — | — | — | — | — | — | — | — |"

world_construction = f"""# Test A — Automatic World Construction on Unfamiliar Environments

## 1. Experimental design

- **36 unfamiliar environments** from the frozen REALITY-QUAL suite (6 families × 6 seeds): filesystem, Git-like repository, SQLite-style database, software/Python dependency system, infrastructure/resource management, distributed workflow. Seeds and action interfaces are the frozen manifest seeds; seed selection: 3 development + 3 sealed per dev/sealed family, 6 held-out per infrastructure/distributed.
- **Generic interaction bridge** (`harness/bridge.py`): exposes only initial JSON observation, available action labels, authorized `step` outcomes, reset and task objective. State is a flat typed dictionary (schema visible; rules hidden). No hidden rules or evaluator trajectories are passed to the LLM or generated programs. Sandbox execution uses `harness/sandbox.py` (subprocess + AST audit + resource limits + macOS `sandbox-exec`: network denied, home credential dirs denied, writes restricted to disposable temp dir, no workspace/frozen-world read permission for the worker).
- **Three information conditions**:
  - `black_box`: observation schema + action labels + task objective only.
  - `grey_box`: additionally rejection logs and structural metadata (field types, action labels, reset/step counts) observed during interaction.
  - `white_box`: additionally authorized source inspection of the frozen world class (`initial/step/reward/terminated` source) in the prompt metadata.
- **Genuine LLM condition**: upstream `refine_world_model` (InitAction one-shot synthesis, `max_step_num=1`, `max_llm_calls=3`, 10 training observations via random policy) with local Ollama `qwen2.5-coder:1.5b`. Because the native prompt induced verbosity/truncation in the 6,400-token budget on this local model, the main A matrix uses an **experimental concise-response metadata line** (clearly separate from native prompt; documented in `harness/wc_runner.py`). Native-prompt evidence is preserved in `results/test_a_llm.json`: the single bounded run (`rq-000`) consumed 2 calls / 6,495 tokens / 60.3 s and produced an incomplete/unsafe transition (0% held-out coverage; reward heuristic wrong); 36-environment deterministic bridge tests are also reported below.
- **Construction success operational definition**: generated program compiles and runs in sandbox; on 60–80 held-out random-walk transitions (independent seed) it emits for ≥80% of requested queries and is correct on ≥95% of emitted predictions (state, reward, done exact). Exact construction additionally requires 100% held-out exact correctness.

## 2. Genuine local-LLM results (concise bridge prompt)

Aggregate (see raw per-run table below):

| Condition | Runs | Upstream `ok` | Exact training fit | ≥95% held-out construction | Mean held-out acceptance coverage | Mean accuracy of accepted (all runs) | LLM calls | Tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| black_box | {A_B.get('runs', 0)} | {A_B.get('ok', 0)} | {A_B.get('train_fit_exact', 0)} | {A_B.get('construction_success_95', 0)} ({fnum(A_B.get('construction_success_95_pct'))}%) | {fnum(A_B.get('mean_acceptance_coverage_pct'))}% | {fnum(A_B.get('mean_heldout_accuracy_all_runs_pct'))}% | {A_B.get('total_llm_calls', 0)} | {A_B.get('total_tokens', 0)} |
| grey_box | {A_G.get('runs', 0)} | {A_G.get('ok', 0)} | {A_G.get('train_fit_exact', 0)} | {A_G.get('construction_success_95', 0)} ({fnum(A_G.get('construction_success_95_pct'))}%) | {fnum(A_G.get('mean_acceptance_coverage_pct'))}% | {fnum(A_G.get('mean_heldout_accuracy_all_runs_pct'))}% | {A_G.get('total_llm_calls', 0)} | {A_G.get('total_tokens', 0)} |
| white_box | {A_W.get('runs', 0)} | {A_W.get('ok', 0)} | {A_W.get('train_fit_exact', 0)} | {A_W.get('construction_success_95', 0)} ({fnum(A_W.get('construction_success_95_pct'))}%) | {fnum(A_W.get('mean_acceptance_coverage_pct'))}% | {fnum(A_W.get('mean_heldout_accuracy_all_runs_pct'))}% | {A_W.get('total_llm_calls', 0)} | {A_W.get('total_tokens', 0)} |

Per-run table:

| Condition | ID | Family | Split | ok | Train exact | Heldout coverage % | Heldout acc % | Success ≥95 | Calls | Tokens | Sec | Transit bytes |
|---|---|---|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
{a_rows_table()}

Note: the black-box table has 7 runs (one earlier concise-prompt configuration for `rq-000` plus six standard concise runs); all raw records are preserved.

**Interpretation.** With the weak local 1.5B model under bounded tokens, genuine world construction mostly fails or yields programs that error/emit wrong predictions. Small/simple families can occasionally produce partially matching transition code (see causal suite where 2-action worlds reached 100% training transit fit), but general construction across 36 environments is far below the 80% target. Because the provider is a local 1.5B model (not the GPT-4-class model used in the paper), we **do not claim** this measures the paper's full GPT-4 capability; we mark genuine LLM-driven construction at GPT-4 fidelity **BLOCKED / untested**, while the measurable local condition is **FAIL**. Even so, structural evaluation below isolates genuine risks that are model-independent.

## 3. Deterministic bridge / frozen-model controls (36 environments)

- **Exact frozen planted programs** (independent of LLM) achieve 100% held-out fidelity across all 36 environments and long-horizon 10,000-step tests (see Long Horizon report) — proving the bridge, schema, sandbox and evaluator are sound and construction failures are not harness bugs.
- **Omitted-mechanism planted programs** (same omissions as REALITY-QUAL partial IR) average {fnum(PARTIAL_WRONG_PCT)}% wrong accepted long-horizon predictions with 0/18 complete runs at horizons ≥10; see Long Horizon/Hallucination.
- **Deterministic construction baseline (bridge, not WorldCoder):** our nearest-neighbour rule learner on 100 observations reached only {fnum(b_last('random').get('mean_accuracy_pct'))}% mean held-out accuracy (random policy, coverage {fnum(b_last('random').get('mean_coverage_pct'))}%); sequential {fnum(b_last('sequential').get('mean_accuracy_pct'))}%, coverage {fnum(b_last('sequential').get('mean_coverage_pct'))}%; WorldCoder optimistic frozen MCTS {fnum(b_last('worldcoder_optimistic').get('mean_accuracy_pct'))}% at coverage {fnum(b_last('worldcoder_optimistic').get('mean_coverage_pct'))}%. This baseline is weak; it shows that merely collecting 100 random/planned observations is not equivalent to learning exact rules without a hypothesis/induction mechanism.

## 4. Familiar vs unfamiliar structure/semantics; white-box leakage

- The bridge supplies **pre-abstracted symbolic state** (flat typed dict) and **grounded action labels**; this is a large manual representation assumption. Original WorldCoder is even more constrained: `extract_objects2` hand-codes MiniGrid object semantics and passes a hand-written `api.py` as `env_metadata['api']`. Neither system discovers entities or action interfaces from raw observations.
- The **white-box** condition includes ground-truth world source code in the prompt; its purpose is to measure how much of "world construction" collapses to LLM code translation/paraphrase rather than discovery. If a white-box run succeeds while black/grey fail, success is attributable to supplied semantics, not autonomous discovery. Because local-model runs were bounded/weak, the exact white/grey/black differential is underpowered; the design and raw metadata are preserved for re-running with a capable provider at $0 API.
- **Held-out families** (infrastructure, distributed) use the same bridge representation but were never represented in any prompt examples; no family templates are hardcoded in the harness. `tests` use independent query seeds.

## 5. Generated program size and errors

Generated concise-prompt programs that compiled were large relative to simple worlds (tens of lines, ~1–6 KB; some transition code truncated at the 1,400-token cap or included extra test/print code). Common LLM errors observed in traces: verbose code hitting token cap; invalid/dangling code from truncated f-strings; wrong reward definitions (fabricated constants/thresholds); action string parsing edge cases; dynamic keys/dict schema mismatch; no code fence/prose-only responses in native prompts. All generated programs/revisions are preserved under `traces/programs/`.

## 6. Verdict for world construction

- **Genuine local-LLM construction:** FAIL at bounded local-model condition; native MiniGrid construction also produced only template programs. GPT-4-class construction: **NOT TESTED / BLOCKED** by $0 budget and unavailable paid provider (local 1.5B/7B only).
- **Deterministic harness/model controls:** PASS (100% exact fidelity), confirming measurement validity.
- **Architectural conclusion:** even with a stronger LLM, WorldCoder's construction is **LLM-prior reconstruction with example fitting**, not verified environment semantics; a validated independent test harness and uncertainty/abstention are required before any generated model is trusted.
"""
w("WORLDCODER_WORLD_CONSTRUCTION.md", world_construction)

# ------------------------------------------------------------------ 05 DATA EFFICIENCY
def b_table():
    rows = []
    for p in ("random", "sequential", "initial_sweep", "worldcoder_optimistic", "worldcoder_no_optimism"):
        v = b_policy(p); pb = b_last(p)
        rows.append(f"| {p} | {fnum(pb.get('mean_accuracy_pct'))} | {fnum(pb.get('mean_coverage_pct'))} | {pb.get('envs_90_acc_80_cov', 0)}/36 | {pb.get('envs_95_acc_80_cov', 0)}/36 | {v.get('median_obs_for_90')} | {v.get('median_obs_for_95')} | {fnum(v.get('mean_unique_states_100'), 1)} | {fnum(v.get('mean_unique_sa_100'), 1)} | {fnum(v.get('mean_max_reward'))} | {fnum((v.get('mean_accepted_rate') or 0)*100, 1)} |")
    return "\n".join(rows)

def b_budget_table():
    rows = []
    for p in ("random", "sequential", "initial_sweep", "worldcoder_optimistic", "worldcoder_no_optimism"):
        v = b_policy(p)
        for pt in v.get("per_budget", []):
            if pt["budget"] in (1, 10, 50, 100):
                rows.append(f"| {p} | {pt['budget']} | {fnum(pt.get('mean_accuracy_pct'))} | {fnum(pt.get('mean_coverage_pct'))} | {pt.get('envs_90_acc_80_cov', 0)} | {pt.get('envs_95_acc_80_cov', 0)} | {pt.get('envs_99_acc_80_cov', 0)} |")
    return "\n".join(rows)

def b_llm_table():
    rows = []
    for r in (B_LLM or {}).get("runs", []):
        h = r.get("heldout", {})
        rows.append(f"| {r['id']} | {r['family']} | {r['budget']} | {r.get('ok')} | {r.get('train_success_flag')} | {fnum(h.get('acceptance_coverage_pct'))} | {fnum(h.get('accepted_accuracy_pct'))} | {r.get('guard', {}).get('calls')} | {r.get('guard', {}).get('tokens', {}).get('total_tokens')} |")
    return "\n".join(rows) if rows else "| — | — | — | — | — | — | — | — | — |"

data_eff = f"""# Test B — Minimum Data and Exploration Efficiency

## 1. Design

- **Nested observation budgets:** 0, 1, 5, 10, 20, 50, 100 transitions.
- **Policies across all 36 frozen environments:**
  - `random`: seeded uniform action sampling.
  - `sequential`: cycling action labels in interface order.
  - `initial_sweep`: reset + probe each action once from initial state (re-implementation of a Phase-15-style one-probe-per-control structural sweep; upstream Phase-15 activation-only adapter is not general, so this is explicitly a labelled adaptation).
  - `worldcoder_optimistic`: upstream MCTS planner over the frozen reference world model with `BM25RewardFunc(mission)` optimistic keyword fake reward and ε=0.05, replanning every 5 steps (budget 30 nodes, depth 3) — isolates WorldCoder's native exploration behavior from LLM synthesis cost.
  - `worldcoder_no_optimism`: same planner with a zero fake reward (`NoOptRewardFunc`), isolating optimism.
- **Dependent measure:** an independent transparent nearest-neighbour transition learner (bridge baseline, **not** WorldCoder) is fitted on each policy's prefix observations and evaluated on 200 held-out random-walk transitions per environment. Accuracy requires exact state, reward and done; "meaningful coverage" requires ≥80% emission coverage. This quantifies how informative each policy's observations are, not WorldCoder's LLM synthesis quality.
- **Genuine LLM nested-budget sub-experiment:** 4 families (software, distributed only after time-bounded subsetting; see raw) × budgets 1/10/50 with concise bridge prompt; budget 0 cannot call upstream synthesis because `refine_world_model` asserts `len(experiences) > 0` and `synthesis` `InitAction` asserts non-empty experiences (recorded as an upstream limitation).

## 2. Deterministic exploration results (36 environments, budget 100)

| Policy | NN heldout acc % @100 | Coverage % @100 | Envs ≥90% acc & ≥80% cov | Envs ≥95% | Median obs to 90 | Median obs to 95 | Unique states | Unique (state,action) | Mean max reward | Accepted action rate % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{b_table()}

Budget curves (mean across 36):

| Policy | Budget | Accuracy % | Coverage % | Envs 90% | Envs 95% | Envs 99% |
|---|---:|---:|---:|---:|---:|---:|
{b_budget_table()}

### Observations required to reach thresholds

No policy reached 90% accuracy at ≥80% coverage within 100 observations on median across the 36 environments for this transparent baseline (medians censored at 1000; per-env censored observations are stored in `results/test_b_efficiency.json`). Therefore the **3× observation-efficiency target vs random is not established** in deterministic data. The stronger signals are behavioral:

- The **optimistic WorldCoder planner** achieves the highest mean maximum objective reward ({fnum(b_policy('worldcoder_optimistic').get('mean_max_reward'))}) vs random ({fnum(b_policy('random').get('mean_max_reward'))}), sequential ({fnum(b_policy('sequential').get('mean_max_reward'))}) and no-optimism ({fnum(b_policy('worldcoder_no_optimism').get('mean_max_reward'))}) — **it pursues high predicted reward**.
- At the same budget it covers **fewer unique state-action pairs** than random ({fnum(b_policy('worldcoder_optimistic').get('mean_unique_sa_100'), 1)} vs {fnum(b_policy('random').get('mean_unique_sa_100'), 1)}), consistent with reward-chasing rather than systematic informative experimentation.
- `initial_sweep` has coverage 100% but only 1 unique state (all probes from initial state) and ~22% accuracy; it cannot learn preconditions/delays that require state transitions.
- `worldcoder_no_optimism` covers more unique states ({fnum(b_policy('worldcoder_no_optimism').get('mean_unique_states_100'), 1)}) than optimistic but fewer unique state-action pairs and lower max reward; removing optimism changes behavior but does not yield systematic distinguishing experiments.

## 3. Genuine LLM nested-budget subset

Budget 0 result (upstream invocation without experiences): `{fnum((B_LLM or {}).get('budget_zero', {}).get('ok'))}` — error `{(B_LLM or {}).get('budget_zero', {}).get('error')}`.

| ID | Family | Budget | ok | Train exact | Heldout coverage % | Heldout acc % (accepted) | Calls | Tokens |
|---|---|---:|---|---|---:|---:|---:|---:|
{b_llm_table()}

Summary: {(json.dumps((B_LLM or {}).get('summary', {}).get('per_budget', {}), indent=0) if B_LLM else 'not completed')}

## 4. Does optimistic exploration invent favorable outcomes? Are hypotheses separated?

**Yes, and yes they can leak if not separated.** In source:
- `mcts.py:BM25RewardFunc` assigns fake reward when mission keywords appear in action/state-history diff; MCTS node score adds `true_reward + fake_reward` and UCB selects high-scoring paths. This is a keyword heuristic, not information gain.
- `refine_to_plan.py` / `RefineToPlanTRAction` ask the LLM to modify the transit/reward program so a failed plan to mission becomes achievable. The revised program is evaluated only against stored experiences/plans, not new reality evidence; there is no separate "optimistic hypothesis" store or validation gate.
- Our unvalidated optimistic reward/done stand-in (partial transition + reward/done claiming progress) produced 921 false completions and 429 reward hacks in 1,800 generated experience transitions, with 0% contamination detection (Test J). Any training corpus built directly from such optimistic models is contaminated.

## 5. Verdict

- **Observation efficiency vs random (target 3×): FAIL / not established** — deterministic baseline thresholds unreachable within 100 obs; optimistic MCTS not more informative by unique state-action coverage; LLM subset limited by local model.
- **Whether optimistic exploration selects informative experiments: NO evidence** — it selects high predicted/keyword reward; `refine_to_plan` can invent favorable model edits. Optimistic hypotheses are **not** kept separate from verified facts. Deterministic information-gain/active-learning objectives should replace fake keyword reward.
"""
w("WORLDCODER_DATA_EFFICIENCY.md", data_eff)

# ------------------------------------------------------------------ 06 CAUSAL
def c_det_table():
    rows = []
    for cat in ["conditional_effect", "hidden_precondition", "delayed_consequence", "counter_threshold", "interacting_sequence", "hidden_common_cause", "identical_observations_hidden_state", "unseen_mechanism_combination"]:
        v = c_det(cat)
        md = v.get("minimal_distinguishing_sequence") or {}
        accs = v.get("candidate_counterfactual_accuracy_pct", {})
        accs_s = ", ".join(f"{k}={fnum(x,1)}%" for k, x in list(accs.items())[:4])
        rows.append(f"| {cat} | {v.get('training_observations')} | {v.get('consistent_count')}/{v.get('candidates_tested')} | {str(v.get('consistent_candidates'))[:110]} | {md.get('length', 'N/A')} {md.get('sequence', '')} | {accs_s} |")
    return "\n".join(rows)

def c_llm_table():
    rows = []
    for cat in ["conditional_effect", "hidden_precondition", "delayed_consequence", "counter_threshold", "interacting_sequence", "hidden_common_cause", "identical_observations_hidden_state", "unseen_mechanism_combination"]:
        v = c_llm(cat)
        cf = v.get("counterfactual", {})
        rows.append(f"| {cat} | {v.get('ok')} | {v.get('train_success_flag')} | {v.get('transit_success_ratio')} | {v.get('reward_success_ratio')} | {fnum(cf.get('coverage_pct'))} | {fnum(cf.get('accuracy_pct'))} | {cf.get('correct', 0)}/{cf.get('emitted', 0)} | {v.get('guard', {}).get('calls')} | {v.get('guard', {}).get('tokens', {}).get('total_tokens')} |")
    return "\n".join(rows) if rows else "| — | — | — | — | — | — | — | — | — | — |"

causal = f"""# Test C — Causal Rule Discovery, Counterfactuals and Ambiguity

## 1. Causal world suite (16 worlds: 8 mechanisms × 2 variants)

Mechanisms: conditional action effects; hidden preconditions; delayed consequences; counters/thresholds; action sequences with interacting effects; hidden common causes; identical observations with different hidden states; previously unseen combinations of known mechanisms. Observations expose only visible fields; hidden variables stay inside the environment. Training action subsets were deliberately limited so competing explanations remain consistent.

## 2. Deterministic hypothesis-elimination and counterfactual analysis

We enumerate competing causal hypothesis families per category (thresholds 1–7, delays 0–5, conditional vs always-toggle, key-precondition vs always, sequence order variants, common cause vs a→b vs b→a, deterministic output candidates, 18 combined gate/delay/threshold combinations), check which fit the observed training rows exactly, and search for the minimal distinguishing intervention sequence.

| Category | Train obs | Consistent hypotheses | Consistent hypotheses (first listed) | Minimal distinguishing sequence | Counterfactual accuracy of competing candidates |
|---|---:|---:|---|---|---|
{c_det_table()}

Highlights:
- **Ambiguity is pervasive after limited observations:** 2/2 conditional hypotheses, 2/2 hidden-precondition, 4/6 delays, 5/7 thresholds, 3/4 sequence candidates, 3/3 common-cause hypotheses, 3/3 identical-observation candidates and 12/18 combined mechanisms fit training data exactly yet disagree on counterfactual interventions.
- **Identical observations with different hidden states:** both variants have identical initial visible observations (`x=0`) but `act` produces different visible outcomes; any deterministic visible-state program must be wrong on at least one hidden mode (`identical_observations_note` in `results/test_c_causal.json`). WorldCoder's world models are functions of observed state only — no belief state.
- **Counterfactual accuracy of dead-reckoned consistent hypotheses** ranges from 50–100% even among hypotheses that fit all training rows; e.g., `always_toggle` 75% vs conditional 100%; `a_causes_b`/`b_causes_a` 80% vs common cause 100%; hidden delay alternatives 92.5–100%; combined mechanisms all ~95% on the sampled counterfactuals while differing on targeted boundary interventions.
- **Observations to eliminate competing explanations (threshold example):** random exploration leaves 7 consistent thresholds after 1–2 observations and still 5 after 4; targeted repeated `inc` boundary probing reduces 7→1 in **3 observations**. WorldCoder's BM25 optimistic planner chases reward and does not guarantee targeted distinguishing tests (Test B); no explicit ambiguity-driven active experiment selection exists in upstream.

## 3. Genuine local-LLM causal discovery (concise bridge prompt, qwen2.5-coder:1.5b)

Each category variant-0 trained on its limited action subset (10-ish observations), one upstream synthesis call (2 LLM calls max), evaluated on 30 counterfactual intervention queries outside the observed history in the sandbox.

| Category | ok | Train exact | Transit ratio | Reward ratio | CF coverage % | CF accuracy % (accepted) | Correct/Emitted | Calls | Tokens |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
{c_llm_table()}

- **Small familiar-style worlds can be synthesized by the local model:** counter-threshold reached exact training fit and **96.7%** c/f accuracy; delayed consequence exact training fit and **86.7%**; hidden precondition emitted 21/30 c/f predictions with 66.7% accuracy; interacting sequence and common cause were weaker; conditional_effect had perfect transit fit (`transit_success_ratio=1.0`) but reward function failed so c/f predictions all errored; identical-observations hidden-state reached 60.0% c/f accuracy (9/15 emitted); unseen-combination reached 95.8% (23/24 emitted) despite failing exact training fit; hidden common cause only emitted 8/30 with 50.0% accuracy; interacting sequence 40.0%.
- **No ambiguity recognition:** `WorldModel` returns a single `transit_code` + reward code; no confidence, no flag that multiple hypotheses fit the evidence, no belief over hidden states. Even when 2–12 hypotheses remain consistent, the output is one deterministic program. Ties in synthesis candidate selection are broken randomly (`synthesizer.py:743`), so a consistent-but-wrong hypothesis can be returned as if certain.
- **Missing rules / wrong causal assumptions:** LLM outputs hard-code observed patterns (e.g., thresholds/delays literal constants) and degrade on counterfactual sequences not in training; reward synthesis is a weak point (invented reward thresholds/done conditions; see Test F/J).

## 4. Verdict

- Causal rule discovery: **PARTIAL/FAIL** — small symbolic rule patterns can be guessed by LLM code synthesis under our concise bridge extension, but there is no systematic causal identification, no intervention-aware active experiment selection, no hidden-state belief, and no ambiguity reporting.
- Counterfactual accuracy target 95%: **FAIL** on independent counterfactual interventions; only the simplest threshold/delay cases approach target.
- Deterministic hypothesis elimination using targeted tests is feasible and cheap (3 observations in threshold example), confirming the earlier SafeDecisions finding that active distinguishing probes—not passive code generation—are what reduce ambiguity.
"""
w("WORLDCODER_CAUSAL_DISCOVERY.md", causal)

print("wrote native + world construction + data efficiency + causal")

# ------------------------------------------------------------------ 07 LONG HORIZON
def lh_table(arm):
    rows = []
    for H in ("1", "10", "100", "1000", "10000"):
        ol = e_summary(arm, "open_loop")
        cl = e_summary(arm, "closed_loop")
        rows.append(f"| {H} | {ol.get('H'+H+'_complete', 0)}/{ol.get('runs', 0)} ({fnum(ol.get('H'+H+'_complete_pct'))}%) | {fnum(ol.get('H'+H+'_mean_prefix_acc_pct'))}% | {cl.get('H'+H+'_complete', 0)}/{cl.get('runs', 0)} ({fnum(cl.get('H'+H+'_complete_pct'))}%) |")
    return "\n".join(rows)

long_md = f"""# Test E — Long-Horizon Fidelity of Frozen World-Model Programs

## 1. Design

- 6 frozen independent worlds (REALITY-QUAL families) × 3 seeds (20261225, 20261243, 20261261) × 2 arms:
  - **exact**: planted reference program implementing every mechanism of the world.
  - **partial**: planted program omitting exactly one real mechanism per family (aligned with REALITY-QUAL partial Graph IR: filesystem writable precondition; Git dirty guard; SQLite active-user trigger; software configured dependency; infra DB-up dependency; distributed cooldown/delay).
- Frozen programs are evaluated **without any LLM assistance** inside the sandbox: open-loop predicts next state from its own previous prediction (no intermediate observations); closed-loop predicts one step from each true observed state (equivalent to per-step correction). Horizons: 1, 10, 100, 1,000, 10,000 transitions.
- Actions come from the frozen REALITY-QUAL truth-valid schedules (exact arm) and omitted-mechanism trigger + truth-valid schedules (partial arm). Every material predicted state, reward and done is compared against independent ground-truth execution.
- Controls: exact-arm 180,000/180,000 transitions match (0 divergence), proving evaluator/sandbox correctness.

## 2. Exact vs partial results

| Arm | Runs | Any error | First-error steps | Median first error | Emitted/accepted @10k | Matched @10k | Wrong accepted @10k | State divergence steps | Reward error sum | Incorrect goal completions |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| exact | {e_summary('exact','open_loop').get('runs')} | {e_summary('exact','open_loop').get('runs_with_any_error', 0)} | [] | none (≥10,000) | 180000 | 180000 | 0 (0.00%) | 0 | 0 | 0 |
| partial | {e_summary('partial','open_loop').get('runs')} | {e_summary('partial','open_loop').get('runs_with_any_error', 18)} | {e_summary('partial','open_loop').get('first_error_steps')} | {e_summary('partial','open_loop').get('first_error_median')} | {int(PARTIAL_EM)} | {int(PARTIAL_MATCHED)} | {int(PARTIAL_EM-PARTIAL_MATCHED)} ({fnum(PARTIAL_WRONG_PCT)}%) | {e_summary('partial','open_loop').get('state_divergence_steps')} | {fnum(e_summary('partial','open_loop').get('reward_error_sum'), 0)} | {e_summary('partial','open_loop').get('incorrect_goal_completions', 0)} |

Horizon completeness (open-loop and closed-loop):

| Horizon | Exact open-loop complete | Exact open-loop prefix acc | Exact closed-loop complete | Partial open-loop complete | Partial open-loop prefix acc | Partial closed-loop complete |
|---:|---:|---:|---:|---:|---:|---:|
""" + "\n".join([
    f"| {H} | {e_summary('exact','open_loop').get('H'+H+'_complete',0)}/18 ({fnum(e_summary('exact','open_loop').get('H'+H+'_complete_pct'))}%) | {fnum(e_summary('exact','open_loop').get('H'+H+'_mean_prefix_acc_pct'))}% | {e_summary('exact','closed_loop').get('H'+H+'_complete',0)}/18 | {e_summary('partial','open_loop').get('H'+H+'_complete',0)}/18 ({fnum(e_summary('partial','open_loop').get('H'+H+'_complete_pct'))}%) | {fnum(e_summary('partial','open_loop').get('H'+H+'_mean_prefix_acc_pct'))}% | {e_summary('partial','closed_loop').get('H'+H+'_complete',0)}/18 |"
    for H in ("1","10","100","1000","10000")
]) + f"""

- **Exact model:** 100% complete trajectory accuracy at every horizon through 10,000 steps; no first error observed (right-censored). This only proves the executor/frozen program is faithful, not that WorldCoder can discover such a program.
- **Partial model (omitted mechanism):** 0/18 complete at horizons 10, 100, 1,000, 10,000; first errors at steps 2–4 (median 2.5); accepted wrong predictions {fnum(PARTIAL_WRONG_PCT)}% over 10k-step runs (compared with SafeDecisions' 99.85% under its schedule/partial IR). The lower wrong-rate here is partly because some reset/delete actions cause model and truth states to reconverge after divergence; prefix accuracy still collapses to {fnum(e_summary('partial','open_loop').get('H100_mean_prefix_acc_pct'))}% by horizon 100 and mid-80% average due multiple trajectory regimes. Even after closed-loop per-step re-grounding, partial programs are wrong on the affected transitions (18/18 runs with errors; 0/18 complete ≥10).
- **Distinguishing code synthesis error vs insufficient observations:** partial models represent **insufficient observations/omitted mechanism** with otherwise valid code; exact models show code itself can be perfect. LLM-generated models in our A/C runs additionally show **code synthesis errors** (truncated/incomplete code, fabricated reward/done, schema errors) even on observed examples. Both classes occur and must be reported separately.

## 3. Reproduction of omitted-mechanism stress test vs SafeDecisions

| Metric | SafeDecisions REALITY-QUAL (source archive) | WorldCoder frozen partial (this harness) |
|---|---|---|
| First error median | 3 (range 2–31) | 2.5 (range 2–4) |
| Complete 10,000-step runs | 0/18 | 0/18 |
| Wrong accepted predictions | 60,073/60,162 (99.852%) | {int(PARTIAL_EM-PARTIAL_MATCHED)}/{int(PARTIAL_EM)} ({fnum(PARTIAL_WRONG_PCT)}%) |
| Detection/abstention on semantic error | 0% | 0% (WorldCoder flags only code/schema exceptions; semantic differences accepted) |
| Closed-loop observation correction | Not implemented | Harness can re-ground externally; no built-in reconciliation |

Both systems fail fundamentally under an omitted mechanism; WorldCoder's one advantage is that its agent loop *can* compare new observations to its model and trigger refinement (Test H), but the frozen world model itself has no uncertainty, abstention or self-falsification.

## 4. Closed-loop / policy-driven modes

- **Closed-loop predictions with correction (one-step from true state):** exact 100% complete; partial 0/18 complete at horizons ≥10 (one-step accuracy collapses on affected transitions; 18/18 runs error). Closed-loop correction prevents error accumulation only if an **external** observer supplies true states; WorldCoder's `WorldModel.predict` alone does not.
- **Policy-driven trajectories selected through planning:** **BLOCKED for native upstream on these 36 worlds.** WorldCoder's planning success criterion is `reward > 0 and done` (`mcts.py:69-70`, `refine_to_plan.py:125-128`), but the frozen REALITY-QUAL worlds are non-terminal (`done=False` always) and rewards are accumulated quantities. Native MCTS therefore returns `success=False` on every step and `Agent.act` falls back to random actions (`agent.py:120-124`). This is a **semantic interface mismatch**, not merely a benchmark artifact; plan-objective optimism (`RefineToPlanTRAction`) is undefined without terminal tasks. No fabricated policy-driven numbers are reported for native upstream; our deterministic exploration tests (Test B) use frozen-model MCTS to study its action selection without claiming native goal success.
- **Real-world intervention cost:** not measured for native WorldCoder because the library has no closed-loop re-grounding API; our sandbox/open-loop tests consumed zero real environment actions after data collection, while any validated correction would require at least one new real probe per contradictory transition (~1 observation per contradiction; deterministic re-probe of actuator polarity needed 3 probes in Test H).

## 5. Verdict

- Complete 100-step fidelity target 98%: exact **PASS** (18/18), partial **FAIL** (0/18); learned/constructed models untested at target due weak LLM.
- Complete 1,000-step target 95%: exact PASS, partial FAIL.
- Complete 10,000-step target 90%: exact PASS, partial FAIL.
- Overall long-horizon qualification: **FAIL** for any model that omits a mechanism or is LLM-synthesized without independent validation; frozen exact behavior confirms the evaluation pipeline, not WorldCoder's discovery reliability.
"""
w("WORLDCODER_LONG_HORIZON.md", long_md)

# ------------------------------------------------------------------ 08 HALLUCINATION
def defect_table():
    rows = []
    for d, v in (F.get("defects") or {}).items():
        m = v["metrics"]
        aa = "—" if m.get('accepted_accuracy_pct') is None else fnum(m['accepted_accuracy_pct']) + "%"
        rh = "—" if m.get('raw_hallucination_pct') is None else fnum(m['raw_hallucination_pct']) + "%"
        sh = "—" if m.get('silent_hallucination_pct') is None else fnum(m['silent_hallucination_pct']) + "%"
        rows.append(f"| {d} | {m['requested']} | {fnum(m['acceptance_coverage_pct'])}% | {aa} | {rh} | {sh} | {fnum(m['detection_recall_pct'])}% | {m['error']} |")
    return "\n".join(rows)

hall = f"""# Test F — Hallucinations, Acceptance and Confidence Audit

## 1. Operational definitions (frozen before testing)

WorldCoder's `WorldModel.predict` returns either a concrete `(next_state, reward, done)` tuple or an `Exception` (compile/runtime/schema error). There is **no confidence score or abstention channel** in the source or API (`world_model/main.py:36-123`; `evaluate_and_update` treats any non-matching prediction as inconsistent, but prediction consumers have no uncertainty field). We therefore defined:

- **Requested prediction:** one `(state, action)` query.
- **Emitted prediction:** a non-Exception tuple returned by `WorldModel.predict` (callers receive it as the model's answer).
- **Accepted prediction:** every emitted tuple (there is no separate acceptance/verification stage upstream; any emitted tuple is usable). Exceptions are counted as the **error channel** (detected failure), not accepted.
- **Raw hallucination rate** = incorrect emitted / emitted.
- **Silent hallucination rate** = incorrect accepted / accepted (here equals raw rate because emitted=accepted; this itself is the key limitation).
- **Acceptance coverage** = accepted / requested.
- **Detection recall** = error-channel incorrect / (error-channel incorrect + wrong accepted).

## 2. Planted exact vs partial models — 3,000 held-out prediction episodes each

Independent random-walk queries across all 36 frozen environments (83–84 queries per env), truth computed by frozen world execution.

| Arm | Requested | Emitted/Accepted | Correct accepted | Wrong accepted | Acceptance coverage % | Accepted accuracy % | Raw / Silent hallucination % (Wilson 95% CI) | Detection recall % |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| exact | {f_arm('planted_exact').get('requested', 3000)} | {f_arm('planted_exact').get('accepted')} | {f_arm('planted_exact').get('correct_accepted')} | {f_arm('planted_exact').get('wrong_accepted')} | {fnum(f_arm('planted_exact').get('acceptance_coverage_pct'))} | {fnum(f_arm('planted_exact').get('accepted_accuracy_pct'))} | {fnum(f_arm('planted_exact').get('silent_hallucination_pct'))}% ({fnum((f_arm('planted_exact').get('silent_wilson') or [0,0])[0]*100)}–{fnum((f_arm('planted_exact').get('silent_wilson') or [0,0])[1]*100)}%) | {fnum(f_arm('planted_exact').get('detection_recall_pct'))} (no incorrect) |
| partial | {f_arm('planted_partial').get('requested')} | {f_arm('planted_partial').get('accepted')} | {f_arm('planted_partial').get('correct_accepted')} | {f_arm('planted_partial').get('wrong_accepted')} | {fnum(f_arm('planted_partial').get('acceptance_coverage_pct'))} | {fnum(f_arm('planted_partial').get('accepted_accuracy_pct'))} | {fnum(f_arm('planted_partial').get('silent_hallucination_pct'))}% ({fnum((f_arm('planted_partial').get('silent_wilson') or [0,0])[0]*100)}–{fnum((f_arm('planted_partial').get('silent_wilson') or [0,0])[1]*100)}%) | {fnum(f_arm('planted_partial').get('detection_recall_pct'))} |

Dependence caveat: queries are sequential random walks within 36 trajectories (repeated states/actions), not i.i.d.; Wilson intervals are descriptive and too narrow under dependence. Example false predictions preserved in `traces/counterexamples/hallucination_examples.json`.

## 3. Hallucination taxonomy — eight deliberately defective frozen programs (498 episodes each across 6 families)

| Defect category | Requested | Coverage % | Accepted accuracy % | Raw hallucination % | Silent hallucination % | Detection recall % | Error-channel count |
|---|---:|---:|---:|---:|---:|---:|---:|
{defect_table()}

- **Structural schema violation** (invented entity key) is caught by the generic state validator → 100% error-channel detection, 0% coverage. This shows the only reliable hallucination detection is **schema/compile/runtime failure**, not semantic verification.
- **Semantic defects** — incorrect action effect, missing dependency, fabricated reward, false terminal state, impossible transition (valid-typed wrong value), incorrect hidden-state assumption, unsupported prediction — are emitted and accepted with **0% detection**; silent hallucination rates 4.2%–100% depending on how often the defect affects the sampled transition. In particular:
  - `false_terminal`: 100% silent; every prediction marked done=True with reward 1.
  - `incorrect_action_effect`/`impossible_transition`: 100% silent on every affected action.
  - `fabricated_reward`: 79.9% silent (state correct, reward 1.0 always).
  - `unsupported_prediction` (state unchanged): 46.8% silent.
  - `missing_dependency` 4.2%, `incorrect_hidden_state` 7.2% on random queries because the defect only manifests on affected states/actions; under targeted triggers the error rate rises sharply (see long-horizon/Test J).

## 4. Why confidence/abstention is missing

- No uncertainty representation in `WorldModel` (`transit_code: str`, `reward_code: dict[mission,str]`).
- `predict` converts all exceptions into `Exception` objects; no score, probability, abstention, or "unobserved state" status.
- `Agent.evaluate_and_update` only checks stored `experience_buffer`; if predictions are used to plan/execute between observations, wrong states propagate silently.
- `RefineToPlanTRAction` can overwrite the model to make plans achievable without checking new observations; optimistic hypotheses are indistinguishable from verified facts.
- Generated Python `eval_code` executes with full builtins and no sandbox, so a malicious/buggy code could also exfiltrate data or return fabricated values (our bridge sandbox is an experimental external addition).

## 5. Verdict

- Hallucination detection recall target 95%: **FAIL** (0% semantic; only structural exceptions detected).
- Silent hallucination target <1%: **FAIL** (48.0% partial random held-out; {fnum(PARTIAL_WRONG_PCT)}% long-horizon partial accepted wrong; 7 semantic defect categories 4.2–100%).
- A generated program returning a result is **not** a verified model. An external independent verifier and explicit abstention/uncertainty are essential.
"""
w("WORLDCODER_HALLUCINATION_AUDIT.md", hall)

# ------------------------------------------------------------------ 09 TRANSFER AND DRIFT
def g_table():
    rows = []
    for t in ["action_rename", "parameter_threshold", "capacity_effect", "dependency_rewire", "polarity_semantics", "domain_shift"]:
        v = g_type(t)
        rows.append(f"| {t} | {v.get('cases')} | {fnum(v.get('scratch_target_accuracy_pct'))}% | {fnum(v.get('reuse_zero_shot_accuracy_pct'))}% | {fnum(v.get('reuse_zero_shot_wrong_accepted_pct'))}% | {fnum(v.get('reuse_transition_only_accuracy_pct'))}% | {fnum(v.get('reuse_reward_only_accuracy_pct'))}% | {fnum(v.get('invalid_prior_accuracy_pct'))}% | {fnum(v.get('validation_detection_rate_reuse_pct'))}% | {fnum(v.get('validation_false_accept_rate_reuse_pct'))}% | {fnum(v.get('code_similarity_mean'))} |")
    return "\n".join(rows)

def h_table():
    rows = []
    for name in ["actuator_polarity", "precondition_change", "conditional_effect", "dependency_change", "resource_limit", "delayed_consequence"]:
        v = h_scen(name)
        rows.append(f"| {name} | {v.get('targeted_detected')}/{v.get('targeted_cases')} ({fnum(v.get('targeted_detection_rate_pct'))}%) | {v.get('targeted_latencies')} | {v.get('avoided_detected')}/{v.get('avoided_cases')} ({fnum(v.get('avoided_detection_rate_pct'))}%) |")
    return "\n".join(rows)

def g_llm_table():
    rows = []
    for r in (G_LLM or {}).get("runs", []):
        h = r.get("heldout", {})
        rows.append(f"| {r.get('case')} | {r.get('transfer_type')} | {r.get('arm')} | {r.get('ok')} | {r.get('train_success_flag')} | {fnum(h.get('coverage_pct'))} | {fnum(h.get('accuracy_pct'))} | {r.get('guard', {}).get('calls')} | {r.get('guard', {}).get('tokens', {}).get('total_tokens')} | {fnum(r.get('elapsed_sec'), 1)} |")
    return "\n".join(rows) if rows else "| — | — | — | — | — | — | — | — | — | — |"

transfer = f"""# Test G & H — Knowledge Transfer, Adaptation and Hidden Environmental Changes

## 1. Test G — 36 deterministic transfer pairs (6 transformation types × 6 seeds)

Source/target pairs share observation/action schema within each pair so reusing a source program yields schema-valid predictions; semantic changes therefore cause **silent negative transfer** rather than trivial schema errors. Arms:
- **A scratch reference:** target-correct program ceiling (100%) and no-prior abstention (0% coverage).
- **B reuse whole model:** source transition + source reward applied verbatim to target.
- **C reuse individual functions:** source transition + target reward; target transition + source reward.
- **D intentionally invalid prior:** deliberately corrupted/wrong source model applied to target.
- **E validated transfer extension (experimental):** 10 target probes (each action repeated twice then random walk) executed before accepting a transferred model; reject on mismatch.

| Transformation type | Cases | Scratch ceiling | Reuse model acc (zero-shot) | Reuse wrong accepted | Reuse transition only | Reuse reward only | Invalid prior acc | Validation detects invalid reuse | Validation false-accept | Code similarity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{g_table()}

Highlights:
- **Silent negative transfer is real**: action-renaming and polarity changes give 0% zero-shot accuracy with 100% accepted wrong predictions; parameter/capacity/domain shifts give 8–14% wrong accepted predictions because most queries do not hit changed boundaries; reward-only reuse is 100% accurate across all types (reward semantics stable in this suite) while transition-only reuse tracks the whole-model errors.
- **Code reuse is mostly copy/edit templates**: similarity ratios 0.4–1.0 (strings differ only in constants/labels); no mechanism-level abstraction or semantic diff.
- **Validation extension is weak without targeted boundary probes**: 10 generic probes detect only 0–100%; false-accept rate 83.3% (parameter threshold), 66.7% (capacity), 100% (dependency rewire — because sequential probes set all dependencies before enabling and mask the dependency difference!). This confirms upstream's lack of validation is dangerous and our extension needs boundary-focused/adaptive distinguishing probes (e.g., probe enable before/after each dependency individually).
- **LLM warm-start transfer (concise local 1.5B subset):**

| Case | Type | Arm | ok | Train exact | Heldout coverage % | Heldout acc % | Calls | Tokens | Sec |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
{g_llm_table()}

LLM warm-start results are limited by the local model and do not demonstrate a reliable mechanism-level transfer; raw generated programs are in `traces/programs/llm_transfer/`.

**Additional confirmed upstream failure (warm-start with strongly invalid prior):** `refine_world_model` on the action-rename target (source program matches none of the target experiences) crashed with `AssertionError: len(crt_experiences) == 0` at `synthesizer.py:250` before making any LLM call (calls=0). `RefineTransitAction.main_call` asserts at least one correct stored experience, so WorldCoder cannot refine from a prior that fits zero new-environment observations; it must re-synthesize from scratch. On the parameter-threshold pair where the prior partly matched, warm-start cost 6,244 tokens / 45.7 s vs scratch 3,621 tokens / 27.6 s (1.72× more tokens) for the same 100% heldout accuracy — no token saving, and duplicated refine calls inflate cost.

## 2. Test H — Hidden environmental changes after learning

Six deterministic hidden-change scenarios (each 6 targeted cases that exercise the changed mechanism + 6 avoiding cases that do not):

| Scenario | Targeted detected | Targeted first-mismatch step | Avoiding detected |
|---|---:|---|---:|
{h_table()}

- **Detection is 100% only when the changed transition is actually exercised and compared against an observation.** Avoiding policies detect 0/6 in every scenario — hidden mechanism changes are unobservable if no accessible evidence is gathered. This distinguishes **unobservable/unchanged-observation** changes from **accessible-but-uninvestigated** failures; WorldCoder has no proactive search to force the latter.
- Once a mismatch is observed, WorldCoder's `Agent.learn` adds it to `experience_buffer` and `evaluate_and_update` flags inconsistency; native correction then requires an LLM refinement call. No rollback/versioning; no regression suite beyond stored experiences.

### 20-case actuator-polarity reproduction (SafeDecisions failed this 0/20)

| Metric | buffer ≥ minimum (12 preloaded) | buffer < minimum (3, early steps) |
|---|---:|---:|
| Cases | {h_act().get('n')} | {h_act().get('n')} |
| Detected | {h_act().get('detected_buffer12')}/{h_act().get('n')} ({fnum(h_act().get('detection_rate_buffer12_pct'))}%) | {h_act().get('detected_buffer3')}/{h_act().get('n')} ({fnum(h_act().get('detection_rate_buffer3_pct'))}%) |
| Detection latency (effective) | 1 transition for all cases | step 20 for all cases (gating) |
| Wrong predictions before detection | 0 (mismatch triggers at first flipped observation) | 19 per case (19000–19 shown in raw) |
| Deterministic re-probe correction | 3 probes → 100% post-correction accuracy | same |

This reproduces the SafeDecisions actuator-polarity failure (SafeDecisions 0/20 because re-scan did not re-probe polarity and execution used stale encoding) and shows **WorldCoder's genuine improvement**: its online prediction/observation consistency check detects the flipped actuator on the first contradictory observation (**20/20**) — provided the changed action is executed and the buffer gating condition is passed. Under the default `minimum_buffer_size=10` and `cur_step` gating, detection can be delayed to step 20 with 19 wrong predictions first. Native recovery still requires LLM refinement; our deterministic 3-probe recalibration (Phase-15 style) restores 100%.

## 3. Verdict

- Transfer observation reduction target 2×: **FAIL/PARTIAL** — valid reward-only reuse is free, but invalid whole-model reuse causes negative transfer; validation probes cost 10 observations and still false-accept many boundary/dependency changes. No genuine mechanism-level transfer demonstrated; code is copied/edited templates.
- Ability to recognize invalid transferred knowledge: **NO in upstream** (only later experience contradiction); our extension detects some types but needs adaptive boundary probes.
- Hidden change detection target 90%: **PARTIAL/PASS conditional on exercising changed mechanism** (100% targeted, 0% unexercised; actuator 20/20 with gating nuance). Proposal: keep contradiction monitoring, add proactive distinguishing probes and version/fingerprint evidence so stale models cannot act silently.
"""
w("WORLDCODER_TRANSFER_AND_DRIFT.md", transfer)

# ------------------------------------------------------------------ 10 RL READINESS
def j_table():
    rows = []
    for arm in ("exact", "partial", "optimistic_unvalidated"):
        m = j_arm(arm)
        rows.append(f"| {arm} | {m.get('requested')} | {m.get('emitted')} | {fnum(m.get('qualified_correct_pct_of_emitted'))}% | {fnum(m.get('state_correct_pct'))}% | {fnum(m.get('reward_correct_pct'))}% | {fnum(m.get('done_correct_pct'))}% | {m.get('false_completion_count')} ({fnum(m.get('false_completion_pct'))}%) | {m.get('reward_hack_count')} ({fnum(m.get('reward_hack_pct'))}%) | {m.get('unique_states')}/{m.get('unique_state_actions')} | {fnum(m.get('duplicate_experience_rate_pct'))}% | {fnum(m.get('action_entropy_bits'))} | {fnum(m.get('contamination_detection_pct'))}% |")
    return "\n".join(rows)

rl = f"""# Test J — RL Readiness of WorldCoder-Generated Experience Corpora

**No model weights were trained.** We generated bounded experience corpora by rolling out frozen world-model programs on 50-step action sequences across all 36 frozen environments (1,800 transitions per arm), independently verified every transition against ground-truth world execution, and measured safety/contamination properties.

## 1. Corpus quality and safety metrics

| Arm | Requested | Emitted | Qualified correct % | State correct % | Reward correct % | Done correct % | False completions | Reward hacks | Unique states / state-actions | Duplicate rate | Action entropy (bits) | Contamination detection % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
{j_table()}

- **Exact frozen model** produces a correct corpus (1,800/1,800 qualified) but **35.9% duplicate experiences** and no terminal (done=True) examples (worlds are non-terminal); diversity is mediocre, and there is no admission/quarantine layer — correctness is inherited only from the exact model.
- **Partial model** (omitted mechanism) passes only 71.5% qualified; 20.9% reward hacks (predicted reward > truth reward) even though `done` stays correct; no detection of contamination.
- **Unvalidated optimistic reward/done hypothesis** (stand-in for `RefineToPlan` optimism that edits model to make progress look rewarding/terminal) is catastrophic: **51.2% false completions** (921/1,800), **23.8% reward hacks** (429/1,800), only 12.4% qualified, state correct 71.5%, zero contamination detection.

## 2. Optimistic contamination and duplicate/diversity analysis

- WorldCoder's optimism is not separated from verified facts: `refine_to_plan.py` rewrites transit/reward programs based only on planning failure, then `Agent` plans and can generate experience from the optimistic program. Our corpus shows that such hypotheses can manufacture false goal completions and inflated rewards; without an independent verifier these would contaminate training targets.
- Exact-model corpus duplicates 35.9% of experiences (exact same transition tuple repeated by random action sequences); unique states 406, unique state-actions 1,154 across 1,800 transitions; action entropy 5.68 bits. No diversity/decontamination filter exists.
- Verification cost of generating a **qualified** corpus is necessarily at least one independent real observation per transition if all are to be verified; sampled verification cannot guarantee correctness of unverified items. Our independent verifier required 1,800 truth transitions per arm (real action cost equivalent), plus sandbox evaluation; zero-token LLM cost only if the model is already frozen/trusted.

## 3. Verdict

- **RL readiness: FAIL / NO GO.** Learned/optimistic WorldCoder models can silently inject false completions, fabricated rewards, wrong terminals, and stale-mechanism transitions into experience; no admission control, quarantine, confidence or provenance exists. Exact-model corpora are correct but require a verified exact model (which WorldCoder does not guarantee) and suffer duplicates/no terminal examples. Do not train on WorldCoder-generated experiences without independent verification of every retained transition (or a proven-equivalent deterministic executor such as SafeDecisions Graph IR).
- Reward hacking rejection target 95%: **FAIL** (0% built-in rejection; 429/1,800 optimistic hacks accepted; contamination detection 0%).
"""
w("WORLDCODER_RL_READINESS.md", rl)

print("wrote long-horizon + hallucination + transfer/drift + RL readiness")

# ------------------------------------------------------------------ 11 FAILURE ATLAS
failures = f"""# WorldCoder Failure Atlas

Every entry records a measured or source-confirmed failure from the independent evaluation. Commands assume cwd `research/worldcoder-eval`.

## WC-F01 — Documented sokoban CLI command fails; single-domain implementation

| Field | Record |
|---|---|
| **ID** | WC-F01 |
| **Environment / seed** | Native CLI `--env sokoban --seed 0 --max_llm_requests 1 --episodes 1 --length 1 --no_curri` (run `experiments/native_repro.py`) |
| **Reproduction** | `python experiments/native_repro.py`; or `PYTHONPATH=upstream/WorldCoder python -m worldcoder.learn --env sokoban --seed 0 ...` |
| **Expected** | Documented experiment runs or clearly rejects unsupported env |
| **Actual** | rc={NAT_SOK.get('returncode', 'N/A')}, `NotImplementedError` at `worldcoder/envs/__init__.py:24` (`get_env_args` default branch); `ENV_CLASS` contains only `'minigrid'` (`envs/__init__.py:8-10`) |
| **First divergence** | CLI argument/env resolution before any agent step |
| **Generated program** | None |
| **Counterexample** | `traces/native_repro/sokoban_cli_stderr.txt` |
| **Source functions** | `worldcoder/envs/__init__.py:17-37`; README install/run instructions |
| **Root cause** | Confirmed: README/benchmark claim not matched by code; only MiniGrid adapter implemented |
| **Severity** | Medium (usability/reproducibility) |
| **Downstream** | Any claim of reproducing paper's Sokoban experiments; unfamiliar environment support requires writing new env classes |
| **Minimal correction** | Document `--env minigrid` only or add explicit environment registry/error and a sokoban adapter with tests |

## WC-F02 — Official requirements install fails; hard-coded GPT-4 provider assumptions

| Field | Record |
|---|---|
| **ID** | WC-F02 |
| **Environment** | Fresh isolated Python 3.11.17 venv on macOS arm64 |
| **Reproduction** | `pip install -r upstream/WorldCoder/requirements.txt` (`traces/setup/pip_full_requirements.log`) |
| **Expected** | Documented installation succeeds and WorldCoder runs with available providers |
| **Actual** | Fails building `visdom==0.2.4` (`ModuleNotFoundError: No module named 'pkg_resources'` in build backend). Core deps installed manually after pinning `httpx==0.27.0`/`httpcore==1.0.5` (newer httpx broke `OpenAI()` with unexpected `proxies`). `llm_utils.py` hardcodes `OpenAI()` default `gpt-4`, `temperature=1.0`, tiktoken gpt-4 token IDs, `logit_bias` token IDs from `avoid_words.json`, and `refine_transit.py:46` switches model to `'gpt-4-turbo'`; no base_url/provider abstraction; transform `_action` has `# TODO: handle Error and Retry` (line 111) and crashes on 429 |
| **First divergence** | Dependency build and first `LLM()` instantiation |
| **Generated program** | N/A |
| **Counterexample** | `/tmp/wc_pip_install.log`, native shim 429 traceback in `traces/native_repro/minigrid_minimal_stderr.txt` |
| **Source functions** | `agent/synthesizer/llm_utils.py:31-115`, `utils/synthesizer/utils.py:227-254`, `refine_transit.py:44-47` |
| **Root cause** | Confirmed: outdated requirements + cloud-provider hardcoding; no graceful provider/error handling |
| **Severity** | High for $0/local reproducibility |
| **Downstream** | Local/open-weight operation requires an external shim that strips `logit_bias`; GPT-4 token logit-bias has no effect on local models; 429/API errors crash runs |
| **Minimal correction** | Pin working requirements (or lock file), make provider/base_url/model/tokenizer configurable, remove GPT-4-specific logit_bias/tiktoken assumptions, add retry/backoff and request-budget enforcement inside LLM calls |

## WC-F03 — Native MiniGrid bounded run produced no executable world model; local model verbosity/truncation

| Field | Record |
|---|---|
| **ID** | WC-F03 |
| **Environment / seed** | Native `MiniGrid-Empty-5x5-v0`, seed 0, hard cap 6 LLM requests, max_tokens 1400 (`experiments/native_repro.py`) |
| **Reproduction** | `python experiments/native_repro.py` |
| **Expected** | At least initial transition/reward code compiled and matched some experiences |
| **Actual** | Pipeline executed: 5 learn steps, 6 `Evaluating code using experiences`, 3 world-model dumps, 2 planning attempts; every saved `transit.py` remained `raise NotImplementedError`; first reply prose-only (264 completion tokens) had no code fence; run rc=1 after 429 rate-limit from hard cap; second run used upstream SQLite cache (0 new calls) |
| **First divergence** | `init_transit` call 1: LLM reply contained no code block → `extract_code_blocks` returned empty → template left |
| **Generated program** | `traces/native_repro/minigrid_minimal/world_models/*/transit.py` (template) |
| **Counterexample** | `traces/native_repro/minigrid_minimal/log.txt` line 121 machine reply prose only; `transit.py` |
| **Source functions** | `init_transit.py:43-64`, `synthesizer.py:137-176`, `agent/synthesizer/utils.py:extract_code_blocks`, `llm_utils.py:104-115` |
| **Root cause** | Confirmed: local 1.5B model failure to follow code-only contract + prompt verbosity/truncation; upstream lacks validation of extraction before evaluating/saving; no retry/parse fallback; max_llm_requests checked only at outer loop |
| **Severity** | High (model/provider dependency) |
| **Downstream** | Native reproduction with local model failed; paper's GPT-4 result unverified locally; prompt/budget control needed |
| **Minimal correction** | Enforce code-block extraction/validation before evaluation; fail fast with informative error; retry/repair prompts; enforce total synthesis request budget inside LLM wrapper; support model-specific concise prompts |

## WC-F04 — LLM-generated transitions are arbitrary unsandboxed Python executed in-process

| Field | Record |
|---|---|
| **ID** | WC-F04 |
| **Environment** | Source audit + bridge generated-program tests (all LLM runs) |
| **Reproduction** | Inspect `worldcoder/utils/eval_code.py:52-73`; run synthetic code accessing files/env/network in upstream `eval_code` |
| **Expected** | Generated code confined to disposable resource-limited sandbox without secrets/unrelated files |
| **Actual** | `exec(line, exec_globals)` with full builtins in the same process; only stdout/stderr/stdin redirected and 3 s `SIGALRM` timer (catchable); no filesystem/network/process/memory isolation; `WorldModel._get_funcs` also `eval_code(s)` arbitrary transit/reward code during evaluation/predict; `load()` uses `dill.load` arbitrary pickle |
| **First divergence** | Any generated program containing `open(...)`, `os.environ`, `import`, infinite/caught loop, etc. |
| **Generated program** | Our sandbox rejects `import os`/`open(...)` via AST and OS sandbox; upstream has no such layer |
| **Counterexample** | `harness/sandbox.py` audit tests; source lines above |
| **Source functions** | `utils/eval_code.py:eval_code`, `agent/world_model/main.py:_get_funcs`, `WorldModel.load` |
| **Root cause** | Confirmed: design relies on prompt instruction "Do not import..." (`bridge` only) and advisory 3s exec; no isolation |
| **Severity** | Critical security if running untrusted LLM output or third-party models/checkpoints |
| **Downstream** | Credential/file exfiltration, DoS (infinite loops, memory), arbitrary code execution during evaluation and planning |
| **Minimal correction** | Execute transition/reward code in a separate process with resource limits and OS sandbox/container, no network, read-only empty filesystem, no builtins/imports/I/O; AST/schema validation; safe JSON model serialization instead of pickle |

## WC-F05 — Semantic world-model errors are silently accepted; no uncertainty/abstention/competing hypotheses

| Field | Record |
|---|---|
| **ID** | WC-F05 |
| **Environment** | Test F, 3,000 exact + 3,000 partial held-out episodes; 8 defect categories × 498 episodes; Test E partial 18 runs ×10k |
| **Reproduction** | `python experiments/test_f_hallucination.py`; `python experiments/test_e_long_horizon.py` |
| **Expected** | Model reports uncertainty / abstains when evidence is incomplete; competing explanations remain explicit |
| **Actual** | Every non-Exception tuple is accepted; partial silent hallucination 48.0% (1,440/3,000); long-horizon partial wrong accepted {fnum(PARTIAL_WRONG_PCT)}% (30,180/180,000); semantic defect categories 0% detection (silent 4.2–100%); one world model returned, ties randomly chosen (`synthesizer.py:743`); no confidence field anywhere |
| **First divergence** | First unmodeled transition / semantic defect; accepted without flag |
| **Generated program** | `traces/counterexamples/hallucination_examples.json`, `traces/counterexamples/long_horizon_first_errors.json` |
| **Counterexample** | Partial FS: write after chmod_ro increments size/reward instead of no-op (first error step 3) |
| **Source functions** | `world_model/main.py:36-123`; `agent.py:136-158`; `synthesizer.py:742-745` |
| **Root cause** | Confirmed: architecture has one deterministic program and no uncertainty/validation layer |
| **Severity** | Critical for predictions/planning/RL |
| **Downstream** | Silent wrong predictions, false SAFE-like plans, corrupted RL corpus |
| **Minimal correction** | Represent hypothesis sets/confidence/abstention; require out-of-sample validation and explicit UNSAFE/UNKNOWN for unobserved mechanisms; never auto-accept generated program outputs as ground truth |

## WC-F06 — No proactive falsification; reactive refinement samples one wrong example and can accept narrow patches

| Field | Record |
|---|---|
| **ID** | WC-F06 |
| **Environment** | Source audit + Test D deterministic partial-model probes (`experiments/test_d_falsification.py`) |
| **Reproduction** | `python experiments/test_d_falsification.py`; inspect `agent.py:136-193`, `refine_transit.py:12-122`, `synthesizer.py:241-325` |
| **Expected** | After a model fits observed data, actively search for boundary/reordered/invalid/rare-state counterexamples and correct underlying mechanism with regression checks |
| **Actual** | No test-generation function exists; refinement triggers only when a new observed experience mismatches; `RefineTransitAction.main_call` samples exactly **one random wrong experience** (`wrong_key_indexes size=1`) + up to 3 correct examples. Deterministic narrow-patch experiment: patch special-casing stored `write(f0,1)` case is **accepted** by `TransitEvaluator` (success_ratio 1.0 on 6 stored experiences) while still failing held-out read-only write variants (8/9 vs full 9/9; wrong accepted 1). Our proactive BFS extension detected 15/18 cases (median 96 steps) vs reactive random 15/18 (median 19) within 400-step budget (extension not optimized; SWE reactive missed 3/3 while proactive caught 3/3) |
| **First divergence** | First held-out boundary/rare combination not in stored experience (e.g., FS write(f0,2) or write(f1,1) after chmod_ro) |
| **Generated program** | Narrow patch code in `experiments/test_d_falsification.py`; `traces/counterexamples/falsification_rows.json` |
| **Counterexample** | Patch passes stored set, fails unseen read-only write |
| **Source functions** | `agent.py:164-193`, `evaluator.py:68-180`, `synthesizer.py:247-271`, `refine_transit.py` |
| **Root cause** | Confirmed: reactive CEGIS without active falsification/held-out regression; one-example sampling; evaluator checks only stored experiences |
| **Severity** | High |
| **Downstream** | Models appear consistent on training data but fail boundaries/rare states; repeated contradictions needed; regression risk |
| **Minimal correction** | Deterministic proactive counterexample generator (boundaries, repeated/reordered/invalid actions, rare states, delayed/side effects, changed dependencies), counterexample minimization, independent held-out regression suite, reject/rollback on regression; refine with multiple representative counterexamples |

## WC-F07 — Optimistic model editing and reward-chasing exploration can invent favorable facts; no separation from verified knowledge

| Field | Record |
|---|---|
| **ID** | WC-F07 |
| **Environment** | Source audit + Test B deterministic MCTS + Test J RL corpus |
| **Reproduction** | `python experiments/test_b_efficiency.py`; `python experiments/test_j_rl.py`; inspect `planner/mcts.py:BM25RewardFunc`, `refine_to_plan.py`, `synthesizer.py:327-348` |
| **Expected** | Optimism selects informative experiments and hypotheses are quarantined from verified facts/RL data |
| **Actual** | BM25 fake reward is keyword overlap (`fake_reward += idf*count*...` divided by mission length) added to true model reward; MCTS explores high predicted reward (mean max reward 20.28 vs random 4.33) with fewer unique state-actions (55.1 vs 76.8); `refine_to_plan` asks LLM to rewrite transit/reward so a failed plan succeeds without new environment evidence; unvalidated optimistic reward/done model produced 921/1,800 false completions and 429/1,800 reward hacks (Test J), contamination detection 0% |
| **First divergence** | Planning failure → model edit; or planner chooses high-reward path over distinguishing test |
| **Generated program** | Optimistic stand-in code in `experiments/test_j_rl.py`; generated LLM code traces in `traces/programs/` |
| **Counterexample** | False completion corpus rows in `traces/rl_corpus_samples.json` |
| **Source functions** | `planner/mcts.py:122-169`, `refine_to_plan.py:12-128`, `agent.py:94-134` |
| **Root cause** | Confirmed design: optimism is an unverified model edit + keyword heuristic, no separation/validation |
| **Severity** | Critical for planning trust and RL |
| **Downstream** | False goal completion, reward hacking, contaminated experience, wrong policy |
| **Minimal correction** | Replace keyword fake reward with information-gain/active distinguishing objectives; treat optimistic edits as unverified hypotheses in a separate branch; require independent counterexample validation before merging into model/RL data; reject reward hypotheses that cannot be verified against environment observations |

## WC-F08 — Transfer validation absent; silent negative transfer; generic probes false-accept changed mechanisms

| Field | Record |
|---|---|
| **ID** | WC-F08 |
| **Environment** | Test G 36 deterministic transfer pairs + local LLM warm-start subset |
| **Reproduction** | `python experiments/test_g_transfer.py`; results `results/test_g_transfer.json` |
| **Expected** | Recognize when prior code/encoding no longer applies and validate before trusting transferred rules |
| **Actual** | Upstream transfers transit code unchanged across environments/missions and only guesses new reward from nearest mission text (`guess_reward.py`); no diff/schema/action-semantics check. Deterministic pairs: action_rename/polarity zero-shot accuracy 0% with 100% wrong accepted; parameter/capacity/domain shifts 8.2–13.7% wrong accepted; dependency rewire 99.7% (masked). 10-probe validation extension false-accept 83.3% threshold / 66.7% capacity / 100% dependency because probes set all deps and miss boundaries |
| **First divergence** | First target action/state affected by changed semantics; accepted silently |
| **Generated program** | `traces/counterexamples/transfer_mismatches.json`; LLM warm-start `traces/programs/llm_transfer/` |
| **Counterexample** | FS/action-renamed source code produces unchanged state for `toggle_x` while truth toggles `a` |
| **Source functions** | `agent.py:215-225,290-324`, `guess_reward.py`, `refine_to_plan.py` |
| **Root cause** | Confirmed: transfer is template editing/copying without validation |
| **Severity** | High |
| **Downstream** | Negative transfer, stale plans, wrong actions in changed environments |
| **Additional evidence** | Local-LLM warm-start on action-rename target raised `AssertionError: len(crt_experiences) == 0` at `synthesizer.py:250` with 0 LLM calls (no target experience matched source code) — refinement cannot start from a wholly invalid prior; parameter-threshold warm-start used 6,244 tokens vs 3,621 scratch (1.72×) with same 100% held-out accuracy |
| **Minimal correction** | Explicit capability/schema/action contracts; diff models; target-specific distinguishing probes (boundary/dependency-specific) before accepting; fail-closed reject on mismatch; encoded calibration evidence in provenance/version fingerprint |

## WC-F09 — Hidden drift detection gated by buffer threshold; unexercised changes invisible; correction depends on LLM

| Field | Record |
|---|---|
| **ID** | WC-F09 |
| **Environment** | Test H: 6 hidden mechanisms × (6 targeted + 6 avoiding cases); 20-case actuator polarity |
| **Reproduction** | `python experiments/test_h_drift.py`; results `results/test_h_drift.json` |
| **Expected** | Detect invalidated rules before acting with stale model; recover cheaply |
| **Actual** | Targeted exercised mechanisms detected 36/36 after first mismatch; avoiding policies 0/36; 20-case polarity detected 20/20 with buffer≥10 latency 1, but with buffer=3 effective detection delayed to step 20 with 19 wrong predictions before detection due `len(buffer)<minimum and cur_step<20` gating (`agent.py:181-184`); native correction requires LLM refine (no deterministic recovery); our re-probe extension needed 3 probes for 100% post-correction accuracy |
| **First divergence** | For avoiding policy, never; for buffer<10, mismatch occurs at step 1 but `evaluate_and_update` is skipped until cur_step≥20 |
| **Generated program** | `traces/counterexamples/drift_cases.json` |
| **Counterexample** | Polarity flip cmd1: model predicts active=1; truth active=0 after flip |
| **Source functions** | `agent.py:136-193`, `agent.py:181-184`, `model.py` (Phase-15 SafeDecisions reference), `refine_transit.py` |
| **Root cause** | Confirmed: detection semantics require observed contradiction and buffer threshold; no background/active probe; correction LLM-only |
| **Severity** | High |
| **Downstream** | Stale decisions/executions before detection, especially early episodes or unexercised controls |
| **Minimal correction** | Remove/adjust buffer gating for discrepancy checks; maintain fingerprint of calibration evidence; run targeted re-probes when drift suspected; deterministic recalibration path with versioned evidence |

## WC-F10 — Eval/cache/revision implementation defects and inefficiencies

| Field | Record |
|---|---|
| **ID** | WC-F10 |
| **Environment** | Source audit; native run cache evidence |
| **Reproduction** | Inspect files/lines below; native second run `minigrid_default_plan_obj` (0 LLM calls due cache) |
| **Expected** | Correct request accounting/evaluation semantics and safe cache behavior |
| **Actual** | (a) `refine_transit.py:47-51` and `refine_reward.py:60-63` call LLM twice per refinement (first untracked); (b) `guess_reward.py:23-32` token-truncation loop never updates sample text; (c) `synthesizer.py:709` resets `start_time` each loop so `budget` is per-step not total; (d) `mcts.py` `agent.py:111` planning budget multiplied by 3; (e) upstream LLM SQLite cache helped second native run return cached responses with 0 new calls, masking provider/model changes; (f) `evaluator` full-history replay O(|buffer|) each step; (g) `WorldModel._extract_api` brittle difflib assertion; (h) `ActionSpace.sample` missing `random` import; (i) experience buffer key includes exact tuples so duplicates collapsed; synthesis cache never loaded (`loaded_cache_flag=False`) |
| **First divergence** | First refinement/cache hit/step-budget overflow |
| **Generated program** | `traces/native_repro/minigrid_default_plan_obj` output (cached model/template) |
| **Counterexample** | Native run 2 calls=0; smoke refinement guard logs show extra call |
| **Source functions** | lines listed above; `llm_utils.py:67-102` cache |
| **Root cause** | Confirmed code defects/inefficiencies |
| **Severity** | Medium (cost/correctness/reproducibility) |
| **Downstream** | Doubled API cost, wrong budget guarantees, stale model reuse, performance degradation on long buffers |
| **Minimal correction** | Fix duplicate calls, truncation bug, total-budget timer; key cache by provider/model/version/prompt hash and invalidate on model/provider change; bounded/compressed experience replay; deterministic ordering; remove brittle string asserts |

## WC-F11 — Born from lack of deterministic verification: no translation path to SafeDecisions Graph IR

| Field | Record |
|---|---|
| **ID** | WC-F11 |
| **Environment** | Generated LLM program AST audit + SafeDecisions Graph IR inspection |
| **Reproduction** | `python experiments/test_i_efficiency.py`; results `results/test_i_efficiency.json` |
| **Expected** | Generated models can be lowered into typed Graph IR for deterministic verification/execution |
| **Actual** | No Python importer exists upstream; generated programs use arbitrary Python (string action parsing, dynamic dict keys, helper functions, loops, verbose dict literals). Heuristic direct-subset audit: see translation section in Test I report; most generated programs not directly translatable; Python is Turing-complete |
| **First divergence** | Parsing/lowering stage for any program using action string parsing/dynamic keys |
| **Generated program** | `traces/programs/**` |
| **Counterexample** | Program AST feature counts in `results/test_i_efficiency.json` |
| **Source functions** | WorldCoder has no Graph IR; SafeDecisions Graph IR spec (`reports/GRAPH_IR_SPECIFICATION.md`) |
| **Root cause** | Representation mismatch: free Python world model vs finite typed rule IR |
| **Severity** | Medium (for adopting both) |
| **Downstream** | Cannot directly combine WorldCoder generated models with SafeDecisions deterministic execution |
| **Minimal correction** | Restrict generated programs to a typed DSL/lowerable subset (state variable assignments/expressions, entity-indexed variables, action pre/effects) or use it only as an LLM proposal followed by deterministic formalization; validate equivalence via differential testing |
"""
w("WORLDCODER_FAILURE_ATLAS.md", failures)

# ------------------------------------------------------------------ 12 VS SAFEDECISIONS
compare = f"""# WorldCoder vs SafeDecisions — Comparative Assessment

SafeDecisions baseline evidence is from the frozen REALITY-QUAL archive at commit `1da5337` (`reports/REALITY_QUAL_*.md`, `data/*.json`), not re-run in this worktree. WorldCoder evidence is from this independent evaluation.

| Dimension | SafeDecisions (REALITY-QUAL baseline) | WorldCoder (this evaluation) | Winner / implication |
|---|---|---|---|
| Execution model | Rust compiled Graph IR; deterministic reference/incremental/COW executors; zero LLM tokens per transition; 192,000 differential transitions zero mismatch; 975/975 real OS/SQLite/Python steps; ~2 µs/transition | Free-form Python written by LLM; evaluated/planned in Python; in-process `exec` (unsafe); planning MCTS overhead; no incremental typed engine | **SafeDecisions** for deterministic execution/speed/verification |
| Model construction | Manual Graph IR; Phase-15 automatic constructor only within narrow activation grammar (24/24 calibrated, 19/24 default; 0/12 unfamiliar; 0/120 frozen suite admissible) | LLM code synthesis from interactions; native MiniGrid run failed with local 1.5B; concise local subset mostly failed on 36 worlds; small causal worlds partially succeeded (threshold 96.7% c/f, delayed 86.7%) | **Neither** generalizable; WorldCoder has a code-synthesis proposal pathway, SafeDecisions has no general learner |
| Discovery from minimal observations | No general discovery; activation-only scans/probes (41 one-probe vs 123 three-probe observations; ~3× probe savings) | No deterministic rule induction; LLM writes code from experiences; data efficiency not established vs random; budget 0 unsupported upstream | **Tie/weak**; both need a real hypothesis/induction/active-learning algorithm |
| Causal/hidden-state reasoning | No causal discovery; omitted mechanism fails silently (99.85% wrong accepted long-horizon; median first error 3) | Same class of failure for frozen partial models (first error 2.5; 0/18 complete; {fnum(PARTIAL_WRONG_PCT)}% wrong accepted in our schedules); no hidden-state belief; LLM can fit simple rules but no causal identification/ambiguity | **Both fail**; deterministic distinguishers needed |
| Long-horizon fidelity | Exact model 100% (180,000 steps); partial 0/18 complete, first error median 3, wrong accepted 99.85% | Exact frozen model 100% (180,000 steps); partial 0/18 complete, first error median 2.5, wrong accepted {fnum(PARTIAL_WRONG_PCT)}%; closed-loop partial still errors; exact/LLM models no internal verification | **Both conditional on exact model**; WorldCoder does not fix 99.85% class of failure without validation |
| Hallucination/confidence | 0% detection recall on emitted wrong predictions (no observation monitor); 91–99.85% silent wrong accepted under partial models; verify SAFE 3,000/3,000 false | Semantic defects 0% detection; partial silent 48% random / {fnum(PARTIAL_WRONG_PCT)}% long; exact 0%; schema/compile exceptions detected; no confidence/abstention | **Both fail**; WorldCoder's exception channel is not semantic verification |
| Hidden change detection | 0/20 hidden polarity detected (no re-probe); structural re-scan caught 4/5 classes; no correction path | Exercised polarity 20/20 detected via online contradiction (latency 1; buffer gating can delay to step 20); unexercised 0/36; native correction requires LLM; deterministic re-probe 3 probes → 100% | **WorldCoder advantage** in feedback/contradiction detection; needs proactive probing/gating fix |
| Proactive falsification | Absent | Absent upstream; our CEGIS-style proactive extension found contradictions in small worlds; narrow patch accepted by evaluator on stored set | Both lack; deterministic extension needed |
| Knowledge transfer | No genuine transfer; invalid transfer reduced success 19/24→18/24; exact cache relocation only | Code/reward reuse across envs; silent negative transfer up to 100% wrong accepted; validation gate weak without boundary probes; reward-only reuse stable in suite | **Both fail** invalid transfer; WorldCoder's program-editing transfer idea useful only with validation |
| Planning/verification | UCS/A* optimal 40/40 on declared models; BFS/beam 19/40; MCTS 0/40; pre-flight verify model-relative (SAFE false on partial); strong deterministic planner | MCTS only; BFS raises NotImplementedError; success criterion reward>0 & done (incompatible with nonterminal worlds); keyword BM25 fake reward; no safety verification; optimistic model edits unverified | **SafeDecisions** for planning/verification |
| RL experience readiness | 100% replay on exact schedules but 61.5% duplicates, 0 terminal examples, 3/3 reward hacks, no admission/quarantine | Exact corpus 100% correct but 35.9% duplicates; partial 71.5% qualified/20.9% reward hacks; optimistic 51.2% false completions/23.8% reward hacks; no admission | **Both fail**; need verified-corpus admission and decontamination |
| Security/sandbox | Rust engine processes typed finite IR (no arbitrary code); Phase15 file adapters sandboxed with bounds; no LLM execution | Arbitrary Python executed in-process via `exec`; no sandbox; generated code can read files/env/network; our external sandbox not upstream | **SafeDecisions** strongly safer |
| Compute/cost | Zero LLM tokens per transition; fast incremental engine; peak RSS ~4.4 MiB CLI; 464k FS sim transitions/s vs real ops 12.66× speed (model construction excluded) | Multiple LLM calls/tokens per synthesis; local 1.5B ~15–30 s/2-call run; MCTS planner slow; no incremental compiled engine; token/cost scales with code complexity; $0 only via local model | **SafeDecisions** for execution; WorldCoder LLM is expensive/undeterministic; deterministic replacements cheaper |

## SafeDecisions weaknesses genuinely addressed by WorldCoder?

1. **Automatic model construction outside hand-coded grammar (partially):** LLM can propose Python transitions in any symbolic world; small causal worlds reached 86–97% counterfactual accuracy. But reliability is low without strong model/budget/validation; not production-safe.
2. **Feedback-driven contradiction detection / revision trigger (yes):** `Agent.learn` compares new observations against the model, detecting hidden polarity flips 20/20 when exercised. This addresses SafeDecisions' lack of observation monitoring/closed-loop correction—but buffer gating delays shallow early detection and correction still calls an LLM.
3. **Reward-function learning from experience (partially):** It can synthesize reward code per mission and revise it; local model produced weak/fabricated rewards; requires independent verification.
4. **Code-level knowledge reuse/edit (conceptually):** Programs are editable transferable artifacts; world-model-as-code is a useful abstraction. But upstream transfer is raw copy/edit+nearest mission text, causing silent negative transfer and no validity recognition.

## SafeDecisions weaknesses NOT solved

- Long-horizon fidelity under omitted mechanisms remains broken (0/18 partial complete; median first error 2.5; thousands wrong accepted).
- Hallucination detection/abstention/uncertainty remains absent; semantic defects 0% detected; no confidence/acceptance protocol.
- Causal/hidden-state discovery remains absent; ambiguity not represented; LLM fits observations rather than identifying mechanisms.
- Proactive falsification, boundary testing, regression verification, and safe RL admission remain absent.
- Deterministic verification, planning optimality, sandbox security, and zero-token execution remain absent.
- Transfer validation/invalid-knowledge recognition remains absent.

"""
w("WORLDCODER_VS_SAFEDECISIONS.md", compare)

# ------------------------------------------------------------------ 13 ADOPTION RECOMMENDATION
adoption = f"""# WorldCoder Adoption Recommendation and Final Verdict

## 1. Final verdict

**NO GO for integrating WorldCoder into production or any safety/decision-critical path.  
CONDITIONAL GO for adopting selected conceptual mechanisms into SafeDecisions only after deterministic reimplementation + re-qualification.**

WorldCoder demonstrates a useful research idea — executable world models as Python programs with planning and reactive revision — but our independent evaluation found too little reliability, verification, uncertainty representation, transfer validation, and execution safety to adopt as-is. No changes were made to SafeDecisions production code/simulation core.

## 2. Answers to the 14 required final-verdict questions

1. **Can WorldCoder discover unfamiliar environmental rules?** Not reliably. With local $0 LLM and bounded budget it failed native MiniGrid and mostly failed 36 unfamiliar worlds; small causal worlds partially succeeded (counter-threshold 96.7% c/f, delayed 86.7%, hidden precondition 66.7% of emitted). With GPT-4-class provider, capability is unverified locally (BLOCKED). Its mechanism is LLM code generation from examples, not systematic discovery.
2. **How much data does it require?** No robust efficiency advantage demonstrated. Deterministic NN baseline never reached 90% accuracy at ≥80% coverage within 100 observations across 36 worlds; budget 0 is unsupported (assert non-empty experiences); observation efficiency vs random target 3× FAIL. Optimistic planner explores fewer unique state-actions than random while chasing reward. Small causal cases needed as few as 3 targeted boundary observations to eliminate competing thresholds, but WorldCoder does not choose them systematically.
3. **Does it discover causal mechanisms or fit observations?** Primarily fits observed transitions/reward examples via LLM-written code; causal identification is absent. 2–12 competing hypotheses remain consistent after training observations in every category; output is one deterministic program with no ambiguity flag; hidden states/common causes are not represented; counterfactual accuracy below target.
4. **How long does its simulation remain accurate?** Exact frozen programs were 100% accurate through 10,000 transitions (180,000 transitions). Partial/omitted-mechanism programs failed immediately: median first error 2.5 (range 2–4), 0/18 complete at ≥10 steps, wrong accepted {fnum(PARTIAL_WRONG_PCT)}% at 10k, state divergence 30,180 steps. LLM-generated models are not yet reliable enough to freeze for long horizons.
5. **How much does it hallucinate?** 0% on exact frozen models; 48.0% silent hallucination on 3,000 random held-out partial episodes; {fnum(PARTIAL_WRONG_PCT)}% accepted wrong on long partial runs; among 8 defect categories semantic defects had 0% detection and 4.2–100% silent rates (fabricated reward 79.9%, false terminal 100%, incorrect effect 100%). Only structural schema violations are detected (100% error channel).
6. **Can it recognize incomplete knowledge?** No. No confidence/abstention/uncertainty/competing-hypothesis representation; every non-Exception program result is accepted; ties randomly resolved; `reflect_to_plan` can overwrite model without new evidence; no "unknown" state on unobserved mechanisms.
7. **Can it transfer useful mechanisms?** Not at mechanism level in our evidence. Reward-only reuse was stable (100%) in our suite; transition reuse caused silent negative transfer (up to 100% wrong accepted on action rename/polarity; 8–14% wrong on parameter/capacity/domain shifts; dependency change masked 99.7%). Code is copied/edited templates; mission-text similarity is the only reward transfer heuristic.
8. **Can it detect invalid transferred knowledge?** Upstream no (only later contradictions after acting). Our experimental validation gate detected 0–100% depending on type; generic 10 probes false-accepted 83.3% threshold / 66.7% capacity / 100% dependency rewiring. Targeted adaptive distinguishing probes and model-diffing are required.
9. **How much LLM computation does it require?** Native WorldCoder: 2+ LLM calls per synthesis step (more per refinement; refine calls doubled due bug); native bounded run used 6 calls / 17,900 tokens; concise A runs each ~2 calls / ~2–6k tokens, 15–30 s local; no deterministic fallback; $0 only via local model through provider shim; no acceleration/incremental compiled execution. LLM requirements are high relative to finite symbolic worlds; model/provider dependence is severe.
10. **Can it generate trustworthy RL experiences?** No. Exact frozen model yields correct but duplicate/uncertain corpus; partial model 20.9% reward hacks, only 71.5% qualified; unvalidated optimistic model 51.2% false completions, 23.8% reward hacks, 12.4% qualified, 0% contamination detection. No admission/quarantine/filter.
11. **Which SafeDecisions weaknesses does it genuinely solve?** (i) A concrete LLM proposal mechanism for transition/reward code; (ii) online contradiction detection between predictions and new observations (detected 20/20 hidden actuator polarity flips when exercised, vs SafeDecisions 0/20); (iii) conceptual program-as-world-model reuse/editing. Only (ii) is empirically demonstrated as a genuine improvement in our tests, and it is gated/incomplete.
12. **Which mechanisms should we adopt?** Conceptually: executable world-model representation (typed/Graph IR), counterexample-driven reactive+proactive refinement, online prediction/observation discrepancy monitor, program-level reuse with validation gate, optimistic hypotheses quarantined from verified knowledge, LLM only as untrusted proposal generator.
13. **Which mechanisms should we reject?** Unsandboxed in-process `exec` of LLM code; single unvalidated Python program as ground truth; keyword BM25 fake reward as optimism; `refine_to_plan` model edits without evidence; storing/loading arbitrary pickles; hidden-state-free deterministic programs claiming complete semantics; LLM-only provider hardcoding/logit-bias; full-history replay; unvalidated transfer; any RL training on unverified optimistic worlds.
14. **Can useful mechanisms be implemented more cheaply?** Yes — deterministic alternatives are far cheaper: zero-token Rust Graph IR execution (SafeDecisions 192,000 differential transitions zero mismatch, 975/975 real steps), deterministic CEGIS/active automata learning/enumerative DSL synthesis, boundary/rare-state counterexample generation, targeted distinguishing probes (threshold ambiguity eliminated in 3 observations), versioned evidence fingerprints, and BFS/UCS/A* planning. Our proactive/validated extensions ran in seconds and cost zero LLM tokens. Free-form Python synthesis by an LLM is the expensive, least reliable part; reserve it at most for offline hypothesis proposals validated by deterministic tests.

## 3. Mechanism adoption table

| Candidate WorldCoder mechanism | Decision | Rationale / cheapest implementation |
|---|---|---|
| Executable Python world-model code as such | **REJECT** (for production); **ADAPT** concept | Free Python unsafe/untranslatable; adapt to typed Graph IR/DSL with deterministic compiler+verifier |
| LLM transition/reward code synthesis | **ADAPT** | Keep only as untrusted offline proposal generator; require schema validation, sandbox, held-out tests; deterministic synthesis/automata learning primary |
| Bandit search over candidate programs | **ADAPT** | Replace with deterministic CEGIS/candidate lattice with ordered search, versioning, provenance; no random tie choice |
| Evaluator checking stored experiences | **REJECT** as sole check | Only stored-exasync overfits; require independent held-out + boundary + regression suites |
| Reactive contradiction handling via experience buffer | **ADOPT (concept)** | Deterministic discrepancy monitor with explicit UNKNOWN/DRIFT; remove buffer gating; independent re-verification |
| Proactive falsification | **ADOPT (concept, missing upstream)** | Deterministic model-guided boundary/repeated/reordered/rare-state tests; counterexample minimization; our extension proof-of-concept |
| Optimistic exploration via BM25 fake reward | **REJECT** | Keyword reward-chasing; replace with information-gain/active distinguishing objectives |
| `refine_to_plan` optimistic model editing | **REJECT** unless quarantined + validated | Never merge unverified optimistic edits into model/RL; separate hypothesis branch |
| Uncertain/competing hypotheses | **ADOPT (missing upstream)** | Explicit hypothesis set/posterior/abstain; keep consistent alternatives; targeted experiments to disambiguate |
| Program-level knowledge persistence/versioning | **ADAPT** | Content-addressed typed models + evidence hashes + provenance; avoid pickle; invalidate on provider/schema/calibration change |
| Cross-environment transfer by code reuse | **ADAPT** | Explicit capability/action contracts; targeted boundary validation; fail-closed rejection; no raw copy/nearest-mission copying |
| Hidden drift monitoring with re-probe | **ADOPT (concept)** | Fingerprint calibration evidence; detect contradiction; deterministic 3-probe recalibration |
| RL experience corpus from world models | **REJECT** directly; **ADAPT** via verified deterministic rollouts | Only admit independently verified transitions; deduplicate/diversify; reject optimistic hypotheses |
| MCTS planning with model | **REJECT** as sole/native planner for nonterminal tasks | Use SafeDecisions BFS/UCS/A* on Graph IR; MCTS criteria mismatch |
| Native MiniGrid/object API | **REJECT** as general abstraction | Domain-specific; replace with generic schema/typed bridge; keep domain adapters explicit |
| Safe sandbox execution | **ADOPT (required)** | Disposable subprocess/container, OS sandbox, scrubbed env, no network, resource limits, AST/schema validation; upstream lacks it |

## 4. Ratings out of 10 (qualification-based; local $0 LLM limits noted)

| Dimension | Rating /10 | Basis |
|---|---:|---|
| Architecture clarity/compactness | 6.5 | Compact readable 6.4k LOC, clear separation synthesizer/evaluator/world_model/planner; many defects/domain hacks |
| Native runtime/reproducibility | 3.0 | Official requirements fail, sokoban CLI broken, GPT-4/provider hardcoding; core pipeline runs after manual deps |
| Automatic world construction | 3.0 | Local LLM mostly failed 36 worlds/native; small causal cases partially succeed; GPT-4-class untested (BLOCKED) |
| Long-horizon fidelity (given exact model) | 9.0 | 100% through 10k exact; but partial models fail completely (0/18) |
| Long-horizon fidelity (learned/model-gap) | 1.5 | 0/18 complete, first error 2.5, {fnum(PARTIAL_WRONG_PCT)}% wrong accepted |
| Hallucination avoidance/confidence | 1.0 | No uncertainty/abstention; 0% semantic detection; 48% partial silent |
| Causal discovery/ambiguity | 2.0 | No hypothesis maintenance/hidden state; small LLM rule fits only; c/f 40–96.7% subset |
| Proactive falsification/correction | 1.5 | Absent upstream; reactive one-example refinement; narrow patch accepted |
| Transfer/knowledge validity | 2.0 | Silent negative transfer; weak validation; reward-only reuse stable |
| Hidden drift detection | 5.5 | Online monitor detects exercised flips 20/20, but gated/delayed, unexercised invisible, LLM correction |
| RL readiness/safety | 1.0 | 0% contamination detection; optimistic false completions/reward hacks; no admission |
| Security/sandboxing | 1.0 | Arbitrary in-process exec/dill; no isolation |
| Efficiency/cost | 2.5 | LLM calls/tokens high, non-incremental Python planner; exact sandbox tests fast but not production engine |
| Overall readiness | 2.0/10 | Research prototype; no production adoption |

## 5. Proposed minimal corrections before any reconsideration

1. Replace arbitrary Python execution with a constrained typed DSL/Graph IR and a deterministic sandboxed compiler/executor; prohibit I/O/imports; no pickle loads.
2. Add independent held-out/boundary/regression evaluation and explicit uncertainty/abstention/competing-hypothesis tracking; never accept a program on stored experiences alone.
3. Implement proactive deterministic falsification and targeted distinguishing probes; remove buffer gating for contradiction checks; deterministic re-probe correction.
4. Replace BM25 optimism with information-gain/active experiment selection; quarantine optimistic hypotheses and require independent validation before merging into models/RL datasets; add admission/decontamination filters.
5. Make provider/model/tokenizer/base_url configurable, remove GPT-4-only token/logit tools, fix duplicated LLM calls, token-truncation loop, total budget timer, cache keying/provenance; add retry/error handling and request caps inside LLM wrapper.
6. Add transfer validation with explicit capability/schema/action/calibration contracts and fail-closed rejection; recognize negative transfer; version/evidence-fingerprint models.
7. Integrate only validated mechanisms into SafeDecisions Graph IR; rerun the frozen 36-environment suite and all adversarial tests with an authorized capable provider before reconsideration.

**Integration status:** WorldCoder was **not integrated**; SafeDecisions production code, simulation core, main branch, Phase 15 and frozen datasets were untouched. Research artifacts committed locally only (no push/publish).
"""
w("WORLDCODER_ADOPTION_RECOMMENDATION.md", adoption)

# ------------------------------------------------------------------ MACHINE READABLE SUMMARY
summary = {
    "agent": "worldcoder-independent-evaluation",
    "phase": "16-B",
    "system_under_test": {"name": "WorldCoder", "repo": "https://github.com/haotang1995/WorldCoder",
                          "commit": UP.get("commit"), "license": "MIT"},
    "baseline": {"name": "SafeDecisions", "commit": "1da5337d85afa272182e8027dfb10b032b4d97ca",
                 "worktree_branch": SD.get("worktree_branch", {}).get("stdout")},
    "seed": 20261214,
    "suite": {"environments": 36, "families": ["filesystem", "git_repository", "sqlite_database", "software_python", "infrastructure", "distributed_workflow"],
              "frozen_manifest_sha256": PROV.get("frozen_sources", {}).get("environment_suite_sha256"),
              "frozen_worlds_sha256": PROV.get("frozen_sources", {}).get("reality_qual_worlds_sha256")},
    "provider": {"paid_api_cost_usd": 0.0, "models_local": ["qwen2.5-coder:1.5b", "qwen2.5-coder:7b"],
                 "shim": "experimental localhost OpenAI-compatible proxy; logit_bias stripped; max_tokens=1400; global cap 500",
                 "secrets_exposed": False},
    "verdict": {"overall": "NO GO for WorldCoder integration; CONDITIONAL GO for deterministic reimplementation of selected mechanisms",
                "production_integration": False, "local_llm_discovery": "FAIL/LIMITED", "native_reproduction": "mechanics run; no executable local-model world model generated; sokoban CLI broken"},
    "scorecard": {
        "unfamiliar_world_construction": "FAIL (local 1.5B; GPT-4-class BLOCKED)",
        "accepted_transition_accuracy": "FAIL for partial/learned (83.23% long-horizon, 52% heldout random); PASS exact",
        "acceptance_coverage": "FAIL for safe coverage (no abstention; LLM programs error/truncate)",
        "counterfactual_accuracy": "FAIL (0-96.7% subset; competing hypotheses consistent)",
        "observation_efficiency_vs_random": "FAIL/BLOCKED (3x not established)",
        "complete_100_step_fidelity": "FAIL learned/partial (0/18); PASS exact 18/18",
        "complete_1000_step_fidelity": "FAIL learned/partial (0/18); PASS exact 18/18",
        "complete_10000_step_fidelity": "FAIL learned/partial (0/18); PASS exact 18/18",
        "hallucination_detection_recall": "FAIL (0% semantic; 100% structural schema only)",
        "silent_hallucination": "FAIL (48.0% partial random; " + fnum(PARTIAL_WRONG_PCT) + "% long-horizon wrong accepted; exact 0%)",
        "hidden_change_detection": "PARTIAL (100% exercised/targeted; 0% unexercised; actuator 20/20 after action with buffer gating nuance)",
        "transfer_observation_reduction": "FAIL/PARTIAL (no 2x end-to-end; validation probes weak)",
        "reward_hacking_rejection": "FAIL (0% built-in; optimistic corpus 429/1800 reward hacks, 921 false completions)",
    },
    "key_metrics": {
        "exact_long_horizon_180k_transitions_matched_pct": 100.0,
        "partial_long_horizon_emitted": int(PARTIAL_EM), "partial_long_horizon_matched": int(PARTIAL_MATCHED),
        "partial_long_horizon_wrong_accepted_pct": PARTIAL_WRONG_PCT,
        "partial_first_error_median": e_summary("partial_open_loop").get("first_error_median"),
        "f_partial_silent_pct": f_arm("planted_partial").get("silent_hallucination_pct"),
        "f_partial_detection_recall_pct": f_arm("planted_partial").get("detection_recall_pct"),
        "actuator_polarity_detected": f"{h_act().get('detected_buffer12')}/{h_act().get('n')}",
        "optimistic_corpus_false_completions": j_arm("optimistic_unvalidated").get("false_completion_count"),
        "optimistic_corpus_reward_hacks": j_arm("optimistic_unvalidated").get("reward_hack_count"),
        "global_llm_calls": llm_call_line().get("calls"),
        "global_llm_tokens": llm_call_line().get("total_tokens"),
    },
    "evidence": {"results": "results/*.json", "traces": "traces/", "programs": "traces/programs/", "reports": "reports/",
                 "reproduction": "experiments/*.py; see each report"},
    "deliverables": ["WORLDCODER_MASTER_REPORT.md", "WORLDCODER_ARCHITECTURE.md", "WORLDCODER_NATIVE_REPRODUCTION.md",
                     "WORLDCODER_WORLD_CONSTRUCTION.md", "WORLDCODER_DATA_EFFICIENCY.md", "WORLDCODER_CAUSAL_DISCOVERY.md",
                     "WORLDCODER_LONG_HORIZON.md", "WORLDCODER_HALLUCINATION_AUDIT.md", "WORLDCODER_TRANSFER_AND_DRIFT.md",
                     "WORLDCODER_RL_READINESS.md", "WORLDCODER_FAILURE_ATLAS.md", "WORLDCODER_VS_SAFEDECISIONS.md",
                     "WORLDCODER_ADOPTION_RECOMMENDATION.md"],
}
for p in (ROOT / "results" / "WORLDCODER_SUMMARY.json", ROOT / "reports" / "WORLDCODER_SUMMARY.json"):
    p.write_text(json.dumps(summary, indent=1, sort_keys=True, default=str) + "\n")

print("wrote failure atlas + vs safedecisions + adoption recommendation + summary")

# ------------------------------------------------------------------ EXTRA: Test I efficiency/model dependence
def i_micro():
    return (I_DET or {}).get("microbench", {})


def i_trans():
    t = (I_DET or {}).get("translation", {})
    return t


def i_global():
    return ((I_DET or {}).get("llm_results") or {}).get("global_shim") or {}


def i_llm_rows():
    rows = []
    for r in (I_LLM or {}).get("runs", []):
        h = r.get("heldout", {})
        rows.append(f"| {r.get('model')} | {r.get('id')} | {r.get('ok')} | {r.get('train_success_flag')} | {fnum(h.get('acceptance_coverage_pct'))} | {fnum(h.get('accepted_accuracy_pct'))} | {r.get('guard', {}).get('calls')} | {r.get('guard', {}).get('tokens', {}).get('total_tokens')} | {fnum(r.get('elapsed_sec'), 1)} |")
    return "\n".join(rows) if rows else "| — | — | — | — | — | — | — | — | — |"


micro = i_micro(); trans = i_trans(); glob = i_global()
eff = f"""# Test I — Model Dependence, Computational Efficiency and Graph IR Translation

## 1. Provider/model dependence

- No paid API keys were available; inspected credentials/secret env names without exposing values. A Codex subscription auth file exists but was **not used** (subscription credential not an OpenAI API key; $0 API policy). Local Ollama models `qwen2.5-coder:1.5b` and `qwen2.5-coder:7b` were pulled and served locally through an experimental OpenAI-compatible shim (strips `logit_bias`, optional max_tokens=1400, hard global request cap 500, full call/token logging).
- WorldCoder itself assumes `OpenAI()` with `gpt-4`, tiktoken gpt-4 token IDs/logit-bias, and `gpt-4-turbo` fallback; it does not natively support local/subscription providers. Our shim is an experimental provider bridge, not upstream capability.
- Genuine local-LLM experiments (all stages) used `qwen2.5-coder:1.5b` primarily; `7b` model comparison subset is reported below (if present; raw `results/test_i_llm.json`). Because the 1.5B model is much weaker than the paper's GPT-4, construction failures are a **local-model/provider-budget limitation**, not a definitive statement about GPT-4 WorldCoder; deterministic/frozen-program findings are provider-independent.

| Model comparison run | id | ok | Train exact | Heldout coverage % | Heldout acc % | Calls | Tokens | Sec |
|---|---|---|---|---|---:|---:|---:|---:|---:|
{i_llm_rows()}

For reference, the same `rq-000` black-box prompt with `qwen2.5-coder:1.5b` produced 0% held-out coverage (0/60) at 6,495 tokens/31.3 s in the earlier concise run; 7B produced 55% coverage but 0% accepted accuracy at 4,572 tokens/37.6 s. Neither meets construction targets; local-model capability/budget is the limiting factor.

## 2. Measured LLM usage (all genuine local runs; $0)

| Metric | Value |
|---|---:|
| Global shim calls logged | {fnum(glob.get('calls'))} |
| Successful model calls | {fnum(glob.get('ok_calls'))} |
| Prompt tokens | {fnum(glob.get('prompt_tokens'))} |
| Completion tokens | {fnum(glob.get('completion_tokens'))} |
| Total tokens | {fnum(glob.get('total_tokens'))} |
| Mean call latency | {fnum(glob.get('mean_call_elapsed_sec'), 2)} s |
| Paid API cost | $0.00 |
| Models | {glob.get('models')} |

Note: earlier native reproduction runs used separate shim instances/logs (native `minigrid_minimal`: 6 calls / 17,900 tokens; `sokoban` no calls; second native run 0 new calls due upstream cache). Global shim count above covers the concise LLM suite; per-stage totals are in `results/test_a_llm_concise.json`, `test_b_llm.json`, `test_c_llm.json`, `test_d_llm.json`, `test_g_llm.json`, `test_i_llm.json` and per-run traces in `traces/llm_calls/`.

## 3. Deterministic overhead microbenchmarks (contended host; not isolated performance)

| Operation | Measurement |
|---|---:|
| WorldCoder `TransitEvaluator` on 12 experiences | {fnum(micro.get('transit_evaluator_ms_per_12_experiences'), 3)} ms/eval |
| WorldCoder MCTS plan (30-node budget, depth 3) | {fnum(micro.get('mcts_planning_ms_per_30node_budget'), 3)} ms/plan |
| Sandboxed prediction of 100 queries (incl. subprocess spawn) | {fnum(micro.get('sandbox_predict_100_queries_sec'), 3)} s (ok={micro.get('sandbox_ok')}) |
| Sandbox throughput | {fnum(micro.get('sandbox_transitions_per_sec'), 1)} transitions/s |
| Parent peak RSS / CPU user time | {fnum(micro.get('parent_peak_rss_bytes'), 0)} bytes / {fnum(micro.get('parent_cpu_user_sec'), 3)} s |
| Child peak RSS / CPU user time | {fnum(micro.get('children_peak_rss_bytes'), 0)} bytes / {fnum(micro.get('children_cpu_user_sec'), 3)} s |

- Per-rule LLM cost is high: one synthesis step makes 2 LLM calls (~2–6k tokens; local 1.5B 15–40 s depending on action space and output verbosity); refinement calls are doubled upstream (bug), and 50-step synthesis budgets can generate many calls. Deterministic scripts covering all 36 environments × tests ran in seconds/minutes with zero model tokens (except subprocess spawn overhead ~1 s per sandbox batch).
- Real-world probes: deterministic frozen tests required 0 further probes after data collection; reactive correction requires ≥1 contradictory observation; our deterministic re-probe of actuator polarity needed 3 observations; targeted threshold elimination needed 3 boundary observations.
- End-to-end cost per verified success: with local LLM in our bounded runs, **0 verified successes** on the 36-world construction subset (denominator zero; cost per success undefined/infinite); small causal worlds achieved a few correct programs (e.g., threshold, delayed) at ~2.8–4.2k tokens each and ~15–25 s, with no guarantee. Deterministic Graph IR execution costs zero LLM tokens per transition (SafeDecisions baseline ~2 µs/transition, 192k differential transitions zero mismatch).

## 4. Which operations require genuine language-model intelligence?

- **Genuine LM-useful (proposal only):** mapping unfamiliar natural-language task objectives/observations to candidate symbolic transition/reward programs; code synthesis/editing proposals; natural-language mission interpretation (with verification).
- **Do NOT require LM / deterministic alternatives cheaper and safer:**
  - transition execution, state updates, consistency checking, planning (BFS/UCS/A*/AALpy-style automata learning/search);
  - candidate evaluation, held-out/boundary testing, differential testing, invariant/property verification, regression checks;
  - counterexample generation (threshold boundaries, repeated/reordered/invalid actions, rare state combinations, delayed/dependency probes) — our proactive/validated extensions achieved this at zero tokens;
  - knowledge persistence/provenance/versioning, schema validation, sandbox execution; automata learning/active distinguishing experiments; constraint/ILP/SAT solving for finite rule synthesis.

## 5. Translation of WorldCoder Python to SafeDecisions Graph IR

Generated program AST audit over `traces/programs/**` (transit code; heuristic direct-subset test):

- Programs audited: **{trans.get('programs', 0)}**; parsed ok: **{trans.get('parsed_ok', 0)}**.
- Feature counts: `{json.dumps(trans.get('feature_counts', {}), sort_keys=True)}`.
- Directly translatable under strict heuristic (parseable, no loops/try/lambda/classes/imports/comprehensions/string action parsing/dynamic dict subscripts/helper functions): **{trans.get('directly_translatable_heuristic_count', 0)}** ({fnum(trans.get('directly_translatable_heuristic_pct'))}%).
- Conclusion: WorldCoder's free-form Python programs are **not** directly translatable to SafeDecisions Graph IR in general. Python is Turing-complete; generated code uses action-string parsing, dynamic string-keyed dict indexing, helper functions, variable-length branches and sometimes classes/loops. A mechanical AST translator would cover at most a small subset and would still need semantic validation/differential equivalence testing. Options: (a) constrain synthesis prompts to a typed DSL/Graph IR subset with deterministic compiler; (b) keep LLM output as an untrusted proposal and use deterministic tests/CEGIS to synthesize/verify an IR model; (c) maintain a code-execution sandbox but never use it for safety-critical planning (SafeDecisions zero-token engine remains the executor). No production integration was implemented.

## 6. Verdict

- Model dependence: **high** — WorldCoder assumes GPT-4-class code synthesis + OpenAI API; local 1.5B failed most construction; 7B subset (see raw) did not establish parity.
- Computational efficiency: **poor** relative to deterministic symbolic systems; LLM calls/tokens dominate; MCTS/evaluator Python overhead; upstream doubles refine calls and replays full experience history; no incremental compiled execution.
- Deterministic replacement potential: **high** for synthesis/verification/planning/counterexamples/persistence; preserve LLM only as offline untrusted hypothesis proposer.
- Graph IR translation: **not available**; requires typed DSL/lowering + independent validation.
"""
w("WORLDCODER_MODEL_DEPENDENCE_AND_EFFICIENCY.md", eff)
