"""Run the 20th task (git_commit_topic_4) for the DeepSeek suite.

This task is added to the DeepSeek 20-task suite. The frozen Qwen results cover the
original 19 tasks only; the 20th is reported separately rather than pretending it has
a paired Qwen result.
"""
import json
import time
import uuid
from pathlib import Path

import agent_bench as ab
import deepseek_agent as ds
import git_world as gw

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
RAW = ROOT / "reports/deepseek/raw"


def main():
    cfgs = [c for c in gw.make_tasks() if c["name"] == "git_commit_topic_4"]
    cfg = cfgs[0]
    spec = gw.SPECDIR / f"{cfg['name']}.json"
    pr = ab.cli("plan", spec, "--algo", "bfs", "--horizon", cfg["horizon"], "--budget", "200000")
    plan = list(pr.get("plan", [])) if pr and pr.get("found") else []
    task = {
        "domain": "git", "cfg": cfg, "spec": spec, "plan": plan,
        "palette": ab.build_palette("git", cfg, spec, plan),
        "goal": ab.goal_text(cfg, "git"), "invariants": ab.inv_text("git"),
        "split": cfg.get("split", "dev"), "horizon": cfg["horizon"],
        "goal_kind": cfg["goal_kind"], "file": cfg.get("file"),
    }
    records = []
    for cond, exec_cond in (("deepseek_native", "A"), ("deepseek_sim", "C")):
        env = ab.make_env(task)
        start = time.time()
        for rnd in range(task["horizon"] + 2):
            if env.done:
                break
            prm = ab.prompt(env, exec_cond)
            session = f"sd-eval-extra-{cond}-{rnd}-{uuid.uuid4().hex[:8]}"
            r = ds.api_call(prm, session)
            u = r["usage"]
            env.model_calls += 1
            env.prompt_tokens = getattr(env, "prompt_tokens", 0) + int(u.get("prompt_tokens", 0))
            env.completion_tokens = getattr(env, "completion_tokens", 0) + int(u.get("completion_tokens", 0))
            rt = (u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
            env.reasoning_tokens = getattr(env, "reasoning_tokens", 0) + int(rt or 0)
            oc = u.get("opencode") or {}
            env.list_cost = getattr(env, "list_cost", 0.0) + float(oc.get("list_cost", 0.0) or 0.0)
            env.raws.append((r["content"] or "")[:200])
            a = ab.parse_action(r["content"], env.current_palette)
            ab.execute(env, exec_cond, a)
            env.rounds += 1
        records.append({
            "task": cfg["name"], "domain": "git", "family": cfg["family"],
            "split": cfg.get("split"), "condition": cond,
            "success": env.success, "unsafe": env.unsafe,
            "native_ops": env.native_ops, "api_calls": env.model_calls,
            "prompt_tokens": getattr(env, "prompt_tokens", 0),
            "completion_tokens": getattr(env, "completion_tokens", 0),
            "reasoning_tokens": getattr(env, "reasoning_tokens", 0),
            "list_cost_usd": getattr(env, "list_cost", 0.0),
            "wall_seconds": time.time() - start,
            "invalid": env.invalid, "ver_reject": env.ver_reject, "rounds": env.rounds,
            "plan": plan, "palette": task["palette"], "raws": env.raws[-4:],
        })
        env.close()
    out = {"task": cfg["name"], "records": records}
    (RAW / "deepseek_extra20.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
