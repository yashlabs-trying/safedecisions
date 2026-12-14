"""Test I - model dependence, computational efficiency and translation analysis."""
import ast
import json
import os
import resource
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite36 import SUITE36, MISSION, SCHEMA, KEY_TYPES
from harness.bridge import BridgeEnv, GenericAction, GenericState
from harness.common import save, save_trace
from harness.planted_models import CORRECT
from harness.sandbox import predict_queries
from harness.evalutil import generate_queries


def load_json(name):
    p = ROOT / "results" / name
    return json.loads(p.read_text()) if p.exists() else None


def summarize_llm_results():
    out = {}
    a = load_json("test_a_llm_concise.json")
    if a:
        out["test_a_concise"] = a.get("summary")
        out["test_a_runs"] = len(a.get("runs", []))
        out["test_a_total_calls"] = sum(r["guard"]["calls"] for r in a.get("runs", []))
        out["test_a_total_tokens"] = sum(r["guard"]["tokens"]["total_tokens"] for r in a.get("runs", []))
    a_native = load_json("test_a_llm.json")
    if a_native:
        out["test_a_native_prompt_runs"] = [
            {"run_id": r.get("run_id"), "ok": r.get("ok"), "train_success_flag": r.get("train_success_flag"),
             "heldout": r.get("heldout"), "guard": r.get("guard")}
            for r in a_native.get("runs", [])[:3]
        ]
    b = load_json("test_b_llm.json")
    if b:
        out["test_b"] = {"summary": b.get("summary"), "budget_zero": b.get("budget_zero"),
                         "runs": [{"id": r["id"], "budget": r["budget"], "ok": r.get("ok"),
                                   "train": r.get("train_success_flag"),
                                   "heldout": r.get("heldout", {}).get("accepted_accuracy_pct"),
                                   "coverage": r.get("heldout", {}).get("acceptance_coverage_pct"),
                                   "calls": r["guard"]["calls"], "tokens": r["guard"]["tokens"]["total_tokens"]}
                                  for r in b.get("runs", [])]}
    c = load_json("test_c_llm.json")
    if c:
        out["test_c"] = c.get("summary")
    d = load_json("test_d_llm.json")
    if d:
        out["test_d"] = [{"id": r["id"], "ok": r.get("ok"), "train": r.get("success_flag"),
                          "heldout": r.get("heldout", {}).get("accepted_accuracy_pct"),
                          "revisions": r.get("revisions"), "calls": r["guard"]["calls"],
                          "tokens": r["guard"]["tokens"]["total_tokens"]} for r in d.get("runs", [])]
    g = load_json("test_g_llm.json")
    if g:
        out["test_g"] = [{"case": r["case"], "type": r["transfer_type"], "arm": r["arm"], "ok": r.get("ok"),
                          "heldout": r.get("heldout"), "calls": r["guard"]["calls"],
                          "tokens": r["guard"]["tokens"]["total_tokens"],
                          "elapsed_sec": r.get("elapsed_sec")} for r in g.get("runs", [])]
    i = load_json("test_i_llm.json")
    if i:
        out["test_i"] = i.get("runs")
    native = load_json("native_reproduction.json")
    if native:
        out["native_reproduction"] = {k: {"llm_calls": v.get("llm_calls"), "llm_tokens": v.get("llm_tokens"),
                                          "log_stats": v.get("log_stats"), "returncode": v.get("run", {}).get("returncode"),
                                          "timed_out": v.get("run", {}).get("timed_out")}
                                      for k, v in native.items()
                                      if isinstance(v, dict) and "llm_calls" in v}
    # global shim log
    shim_log = Path("/tmp/wc_llm_calls.jsonl")
    if shim_log.exists():
        recs = []
        for line in shim_log.read_text().splitlines():
            try:
                recs.append(json.loads(line))
            except Exception:
                pass
        save_trace("llm_calls/shim_all.jsonl", {"calls": len(recs), "records": recs[-2000:]})
        out["global_shim"] = {
            "calls": len(recs),
            "ok_calls": sum(1 for r in recs if r.get("ok")),
            "prompt_tokens": sum(r.get("prompt_tokens") or 0 for r in recs),
            "completion_tokens": sum(r.get("completion_tokens") or 0 for r in recs),
            "total_tokens": sum(r.get("total_tokens") or 0 for r in recs),
            "total_elapsed_sec": sum(r.get("elapsed_sec") or 0 for r in recs),
            "mean_call_elapsed_sec": (sum(r.get("elapsed_sec") or 0 for r in recs) / max(1, len([r for r in recs if r.get("ok")]))),
            "models": Counter(r.get("model") for r in recs),
            "cost_usd": 0.0,
            "provider": "local Ollama qwen2.5-coder:1.5b/7b via experimental OpenAI shim",
        }
    return out


def microbench():
    import nltk
    nltk.download = lambda *a, **k: True
    from worldcoder.agent.synthesizer.evaluator import TransitEvaluator
    from worldcoder.agent.world_model import WorldModel
    from worldcoder.agent.planner.mcts import mcts, BM25RewardFunc
    case = SUITE36[0]
    env = BridgeEnv(case)
    exps = []
    obs = env.observation()
    for a in ["write(f0,1)", "chmod_ro(f0)", "write(f0,1)", "chmod_rw(f0)", "write(f1,2)", "delete(f0)"] * 2:
        out = env.step(a)
        st = GenericState(obs, env.family, env.actions, env.mission)
        ns = GenericState(out.observation, env.family, env.actions, env.mission)
        exps.append({"state": st, "mission": env.mission, "action": GenericAction(a, env.family),
                     "state_next": ns, "reward": out.reward, "done": out.done})
        obs = out.observation
    exp_dict = {(e["state"], e["mission"], e["action"], e["state_next"], e["reward"], e["done"]): e for e in exps}
    ev = TransitEvaluator()
    t0 = time.perf_counter()
    for _ in range(50):
        ev(CORRECT["filesystem"], exp_dict)
    eval_ms = (time.perf_counter() - t0) / 50 * 1000
    wm = WorldModel(CORRECT["filesystem"], {str(env.mission): CORRECT["filesystem"]})
    st = env.state_obj()
    t0 = time.perf_counter()
    for _ in range(20):
        mcts(st, env.mission, wm, fake_reward_func=BM25RewardFunc(env.mission), budget=30, max_depth=3, seed=0)
    plan_ms = (time.perf_counter() - t0) / 20 * 1000
    queries = [[q["state"], q["action"]] for q in generate_queries(env, 100, seed=1)]
    t0 = time.perf_counter()
    res = predict_queries(env.family, CORRECT["filesystem"], CORRECT["filesystem"], env.mission, queries, timeout=30)
    sandbox_s = time.perf_counter() - t0
    rusage = resource.getrusage(resource.RUSAGE_SELF)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {
        "transit_evaluator_ms_per_12_experiences": eval_ms,
        "mcts_planning_ms_per_30node_budget": plan_ms,
        "sandbox_predict_100_queries_sec": sandbox_s,
        "sandbox_transitions_per_sec": 100.0 / sandbox_s if sandbox_s else None,
        "sandbox_ok": res.get("ok"),
        "parent_peak_rss_bytes": rusage.ru_maxrss,
        "parent_cpu_user_sec": rusage.ru_utime,
        "children_peak_rss_bytes": child.ru_maxrss,
        "children_cpu_user_sec": child.ru_utime,
    }


def translation_analysis():
    files = sorted((ROOT / "traces" / "programs").rglob("*.json"))
    programs = []
    for p in files:
        try:
            d = json.loads(p.read_text())
            if d.get("transit_code"):
                programs.append((p, d["transit_code"]))
        except Exception:
            pass
    features = Counter()
    per_program = []
    direct = 0
    for p, code in programs:
        try:
            tree = ast.parse(code)
            parsed = True
        except SyntaxError:
            parsed = False
            features["parse_error"] += 1
            per_program.append({"file": str(p.relative_to(ROOT)), "parse_ok": False})
            continue
        rec = {"file": str(p.relative_to(ROOT)), "parse_ok": True}
        flags = set()
        n_helper = 0
        for node in ast.walk(tree):
            if isinstance(node, (ast.For, ast.While)):
                flags.add("loops")
            if isinstance(node, ast.Try):
                flags.add("try_except")
            if isinstance(node, (ast.Lambda,)):
                flags.add("lambda")
            if isinstance(node, ast.ClassDef):
                flags.add("class")
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                flags.add("imports")
            if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                flags.add("comprehension")
            if isinstance(node, ast.Call):
                fn = node.func
                if isinstance(fn, ast.Attribute) and fn.attr in ("startswith", "endswith", "split", "find", "replace", "strip", "lower"):
                    flags.add("string_action_parsing")
                if isinstance(fn, ast.Name) and fn.id in ("isinstance", "getattr", "setattr", "eval", "exec"):
                    flags.add("introspection_or_eval")
            if isinstance(node, ast.Subscript) and isinstance(node.slice, (ast.BinOp, ast.Call, ast.JoinedStr)):
                flags.add("dynamic_subscript_key")
            if isinstance(node, ast.FunctionDef) and node.name != "transition":
                n_helper += 1
        if n_helper:
            flags.add("helper_functions")
        for f in flags:
            features[f] += 1
        directly = parsed and not (flags & {"loops", "try_except", "lambda", "class", "imports", "comprehension",
                                            "string_action_parsing", "dynamic_subscript_key", "helper_functions"})
        if directly:
            direct += 1
        rec.update({"features": sorted(flags), "directly_translatable_heuristic": directly,
                    "helper_functions": n_helper, "lines": code.count("\n") + 1})
        per_program.append(rec)
    return {
        "programs": len(programs),
        "parsed_ok": sum(1 for r in per_program if r.get("parse_ok")),
        "feature_counts": dict(features),
        "directly_translatable_heuristic_count": direct,
        "directly_translatable_heuristic_pct": (100.0 * direct / len(programs)) if programs else None,
        "note": ("Heuristic direct-subset test: requires parseable code with no loops/try/lambda/classes/imports/"
                 "comprehensions/string action parsing/dynamic subscripts/helper functions. Graph IR has no "
                 "upstream Python importer; full Python transition programs are Turing-complete and need semantic "
                 "lowering plus independent validation even when syntactically restricted."),
        "samples": per_program[:20],
    }


def main():
    out = {"llm_results": summarize_llm_results(), "microbench": microbench(), "translation": translation_analysis()}
    save("test_i_efficiency.json", out)
    print(json.dumps({"global_shim": out["llm_results"].get("global_shim"), "microbench": out["microbench"],
                      "translation_summary": {k: v for k, v in out["translation"].items() if k != "samples"}}, indent=1, default=str))


if __name__ == "__main__":
    main()
