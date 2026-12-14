"""Thin experimental runner around unmodified upstream WorldCoder synthesis/evaluation.

All upstream source files stay untouched. Runtime guards monkeypatch only the LLM call
boundary to enforce request caps and record prompts/responses/tokens ($0 local Ollama).
"""
import copy
import json
import os
import sys
import time
import traceback
from pathlib import Path

import numpy as np

from harness.common import ROOT, UPSTREAM, TRACES, save_trace

if str(UPSTREAM) not in sys.path:
    sys.path.insert(0, str(UPSTREAM))

# Neutralize import-time NLTK network downloads inside upstream mcts module.
import nltk  # noqa: E402
_nltk_download = nltk.download
nltk.download = lambda *a, **k: True

from sqlalchemy import create_engine  # noqa: E402
import worldcoder.agent.synthesizer.llm_utils as llm_utils  # noqa: E402
import worldcoder.agent.synthesizer as syn_pkg  # noqa: E402
import worldcoder.agent.planner.main as planner_main  # noqa: E402
from worldcoder.agent.world_model import WorldModel  # noqa: E402
from worldcoder.envs.base import DefaultMission  # noqa: E402

_ORIG_CALL = llm_utils._LLM.__call__
_ORIG_ACTION = llm_utils._LLM._action
_GUARD = {"active": None}


class LLMBudgetExceeded(RuntimeError):
    pass


def _prompt_text(prompt):
    return [{"role": p.get("role"), "content": p.get("content")} for p in prompt]


def _install_guard(max_requests, trace_dir, run_id, model_filter=None):
    state = {
        "run_id": run_id, "max_requests": int(max_requests), "calls": 0,
        "network_calls": 0, "records": [], "started": time.time(),
        "trace_path": TRACES / "llm_calls" / f"{run_id}.jsonl",
    }
    state["trace_path"].parent.mkdir(parents=True, exist_ok=True)
    _GUARD["active"] = state

    def wrapped_call(self, prompt, model_args=None):
        st = _GUARD["active"]
        if st is None:
            return _ORIG_CALL(self, prompt, model_args)
        if st["calls"] >= st["max_requests"]:
            raise LLMBudgetExceeded(f"LLM request budget {st['max_requests']} exceeded in {st['run_id']}")
        st["calls"] += 1
        t0 = time.time()
        try:
            out = _ORIG_CALL(self, prompt, model_args)
            rec = {
                "run_id": st["run_id"], "call": st["calls"], "role": "request",
                "elapsed_sec": time.time() - t0, "messages": _prompt_text(prompt),
                "model_args_summary": {k: (v if k != "logit_bias" else {"n": len(v)}) for k, v in (model_args or {}).items()},
                "cached": "Retrieved from cache" in (out.choices[0].message.content[:50] if False else ""),
            }
            try:
                content = out.choices[0].message.content
                usage = out.usage
                rec["response"] = content
                rec["usage"] = {"prompt_tokens": getattr(usage, "prompt_tokens", None),
                                "completion_tokens": getattr(usage, "completion_tokens", None),
                                "total_tokens": getattr(usage, "total_tokens", None)}
            except Exception:
                rec["response"] = str(out)[:500]
            st["records"].append(rec)
            with open(st["trace_path"], "a") as f:
                f.write(json.dumps(rec, default=str) + "\n")
            return out
        except LLMBudgetExceeded:
            raise
        except Exception as e:
            rec = {"run_id": st["run_id"], "call": st["calls"], "role": "error",
                   "elapsed_sec": time.time() - t0, "error": f"{type(e).__name__}: {e}"}
            st["records"].append(rec)
            with open(st["trace_path"], "a") as f:
                f.write(json.dumps(rec, default=str) + "\n")
            raise

    def wrapped_action(self, prompt, model_args=None):
        st = _GUARD["active"]
        if st is not None:
            st["network_calls"] += 1
        return _ORIG_ACTION(self, prompt, model_args)

    llm_utils._LLM.__call__ = wrapped_call
    llm_utils._LLM._action = wrapped_action
    return state


def _reset_caches(run_id):
    cache_dir = TRACES / "llm_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    db_path = cache_dir / f"{run_id}.db"
    if db_path.exists():
        db_path.unlink()
    engine = create_engine("sqlite:///" + str(db_path))
    llm_utils.ENGINE = engine
    llm_utils.FullLLMCache.metadata.create_all(engine)
    # Planner cache isolated per run
    plan_dir = TRACES / "plan_cache" / run_id
    plan_dir.mkdir(parents=True, exist_ok=True)
    planner_main.PLAN_CACHE_DIR = str(plan_dir)
    pdb = cache_dir / f"{run_id}_plan.db"
    if pdb.exists():
        pdb.unlink()
    pengine = create_engine("sqlite:///" + str(pdb))
    planner_main.ENGINE = pengine
    planner_main.PlanCache.metadata.create_all(pengine)


def collect_revisions(cache_dir, run_id):
    """Read WorldCoder synthesis step logs written during this run and persist programs."""
    revisions = []
    try:
        import dill
        cdir = Path(cache_dir)
        files = sorted(cdir.glob("step*_logs_*.pkl"), key=lambda p: p.stat().st_mtime)
        for p in files:
            try:
                with open(p, "rb") as f:
                    logs = dill.load(f)
                out = logs.get("output", {})
                exp = out.get("exp_result", {}) or {}
                act = logs.get("action")
                revisions.append({
                    "file": p.name, "step": logs.get("step"), "action": type(act).__name__ if act is not None else None,
                    "transit_code": out.get("transit_code"), "reward_code": out.get("reward_code"),
                    "success_flag": out.get("success_flag"), "success_ratio": out.get("success_ratio"),
                    "transit_success_ratio": exp.get("transit_success_ratio"),
                    "reward_success_ratio": exp.get("reward_success_ratio"),
                    "costs": logs.get("costs"),
                })
            except Exception as e:
                revisions.append({"file": p.name, "error": str(e)})
        outdir = TRACES / "programs" / run_id
        outdir.mkdir(parents=True, exist_ok=True)
        for i, r in enumerate(revisions):
            if r.get("transit_code") is not None:
                (outdir / f"revision_{i:02d}_transit.py").write_text(r["transit_code"])
            if r.get("reward_code") is not None:
                rc = r["reward_code"]
                (outdir / f"revision_{i:02d}_reward.json").write_text(
                    json.dumps(rc, indent=1, default=str) if not isinstance(rc, str) else rc)
    except Exception as e:
        revisions.append({"error": f"collect_revisions: {type(e).__name__}: {e}"})
    return revisions


def run_synthesis(env, exps, condition="black_box", model_name="qwen2.5-coder:1.5b",
                  temperature=0.2, max_step_num=2, max_llm_calls=8, budget_sec=45,
                  seed=0, plan_obj_flag=False, sep_plan_flag=False, run_id=None,
                  init_transit_code=None, init_reward_code=None,
                  envs_to_plan=None, key_missions=None, env_metadata_override=None,
                  wall_timeout=120, concise_prompt=False):
    """Run upstream refine_world_model with runtime request guard and wall timeout."""
    from harness.bridge import experience_dict

    run_id = run_id or f"syn_{env.id}_{condition}_{model_name.replace(':','_')}_{seed}"
    _reset_caches(run_id)
    guard = _install_guard(max_llm_calls, TRACES / "llm_calls", run_id)
    os.environ["OPENAI_BASE_URL"] = os.environ.get("WC_OPENAI_BASE_URL", "http://127.0.0.1:8099/v1")
    os.environ["OPENAI_API_KEY"] = os.environ.get("WC_OPENAI_API_KEY", "local-ollama-no-secret")

    exps_dict = experience_dict(exps)
    if not exps_dict:
        return {"ok": False, "error": "zero experiences: upstream refine_world_model asserts len(experiences) > 0",
                "run_id": run_id, "guard": {k: guard[k] for k in ("calls", "network_calls", "max_requests")}}
    key_missions = set(str(m) for m in (key_missions or [env.mission]))
    envs_to_plan = envs_to_plan or {}
    meta_api = env_metadata_override if env_metadata_override is not None else env.llm_metadata(condition)
    if concise_prompt:
        meta_api = ("# CRITICAL OUTPUT FORMAT: Reply with exactly one short ```python``` code block only. "
                    "No prose. Implement `transition(state, action)` in at most 40 lines by parsing the action "
                    "label compactly (e.g. action.split('('), action.endswith(')')) and using compact rules; "
                    "do not write one verbose branch per action and do not repeat these comments.\n") + meta_api
    env_metadata = {"name": env.family, "api": meta_api, "condition": condition + ("_concise" if concise_prompt else "")}

    t0 = time.time()
    result = {"ok": False, "run_id": run_id, "condition": condition, "model": model_name,
              "n_experiences": len(exps_dict), "guard": guard, "error": None}
    try:
        from worldcoder.agent.synthesizer import refine_world_model
        np_rng = np.random.default_rng(seed)
        fitness, packed = refine_world_model(
            init_transit_code, init_reward_code, exps_dict, envs_to_plan, key_missions,
            env_metadata=env_metadata, llm_default_args={"model": model_name, "temperature": temperature},
            strategy="bandits", verbose=False, max_step_num=max_step_num, budget=budget_sec,
            plan_obj_flag=plan_obj_flag, sep_plan_flag=sep_plan_flag, bandits_C=5.0, np_rng=np_rng,
        )
        transit_code, reward_code_all, best_output, cache_dir = packed
        mission = str(env.mission) if str(env.mission) in reward_code_all else sorted(reward_code_all.keys())[0]
        reward_code = reward_code_all.get(mission)
        if reward_code is None:
            reward_code = reward_code_all[str(env.mission)] if str(env.mission) in reward_code_all else list(reward_code_all.values())[0]
        exp_res = best_output.get("exp_result", {}) if isinstance(best_output, dict) else {}
        tc = best_output.get("total_costs", {}) if isinstance(best_output, dict) else {}
        reward_str = reward_code if isinstance(reward_code, str) else str(reward_code)
        result.update({
            "ok": True,
            "transit_code": transit_code,
            "reward_code": reward_str,
            "reward_code_all": reward_code_all,
            "mission": mission,
            "fitness": fitness,
            "success_flag": best_output.get("success_flag") if isinstance(best_output, dict) else None,
            "success_ratio": best_output.get("success_ratio") if isinstance(best_output, dict) else None,
            "transit_success_ratio": exp_res.get("transit_success_ratio"),
            "reward_success_ratio": exp_res.get("reward_success_ratio"),
            "transit_success_flag": exp_res.get("transit_success_flag"),
            "reward_success_flag": exp_res.get("reward_success_flag"),
            "total_costs_sum": {k: (float(np.sum(v)) if len(v) else 0.0) for k, v in tc.items()} if tc else {},
            "cache_dir": str(cache_dir),
            "transit_bytes": len(transit_code), "transit_lines": transit_code.count("\n") + 1,
            "reward_bytes": len(reward_str), "reward_lines": reward_str.count("\n") + 1,
        })
        result["revisions"] = collect_revisions(cache_dir, run_id)
    except LLMBudgetExceeded as e:
        result["error"] = f"BudgetExceeded: {e}"
        result["budget_exceeded"] = True
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
        result["traceback"] = traceback.format_exc()[-3000:]
    result["elapsed_sec"] = time.time() - t0
    result["guard"] = {
        "calls": guard["calls"], "network_calls": guard["network_calls"],
        "max_requests": guard["max_requests"],
        "tokens": {"prompt_tokens": sum((r.get("usage") or {}).get("prompt_tokens") or 0 for r in guard["records"] if "usage" in r),
                   "completion_tokens": sum((r.get("usage") or {}).get("completion_tokens") or 0 for r in guard["records"] if "usage" in r),
                   "total_tokens": sum((r.get("usage") or {}).get("total_tokens") or 0 for r in guard["records"] if "usage" in r)},
        "trace_path": str(guard["trace_path"]),
        "elapsed_sec": time.time() - guard["started"],
    }
    save_trace(f"runs/{run_id}.json", {k: v for k, v in result.items() if k not in ("transit_code", "reward_code_all")})
    return result


def clear_guard():
    _GUARD["active"] = None
