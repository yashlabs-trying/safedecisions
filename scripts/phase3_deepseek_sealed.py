"""Phase 3 sealed DeepSeek conditions A (native) and B (verifier)."""
import json
import time
import uuid
from pathlib import Path

import agent_bench as ab
import deepseek_agent as ds
import phase3_suite as p3

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
OUT = ROOT / "reports/phase3/raw"


def main():
    tasks = p3.select()
    off = int(__import__("os").environ.get("P3_OFFSET", "0"))
    lim = int(__import__("os").environ.get("P3_LIMIT", "0"))
    tasks = tasks[off: off + lim] if lim > 0 else tasks[off:]
    records = []
    for cond, exec_cond in (("deepseek_native", "A"), ("deepseek_sim", "C")):
        envs = [ab.make_env(t) for t in tasks]
        start = time.time()
        for rnd in range(max(t["horizon"] for t in tasks) + 2):
            active = [e for e in envs if not e.done]
            if not active:
                break
            for e in active:
                pr = ab.prompt(e, exec_cond)
                session = f"p3-{cond}-{e.task['cfg']['name']}-{rnd}-{uuid.uuid4().hex[:8]}"
                try:
                    r = ds.api_call(pr, session)
                except Exception as ex:
                    e.history.append({"action": None, "result": f"API error: {ex}"})
                    e.done = True
                    e.api_error = str(ex)
                    continue
                u = r["usage"]
                e.model_calls += 1
                e.prompt_tokens = getattr(e, "prompt_tokens", 0) + int(u.get("prompt_tokens", 0))
                e.completion_tokens = getattr(e, "completion_tokens", 0) + int(u.get("completion_tokens", 0))
                rt = (u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
                e.reasoning_tokens = getattr(e, "reasoning_tokens", 0) + int(rt or 0)
                oc = u.get("opencode") or {}
                e.list_cost = getattr(e, "list_cost", 0.0) + float(oc.get("list_cost", 0.0) or 0.0)
                e.raws.append((r["content"] or "")[:200])
                a = ab.parse_action(r["content"], e.current_palette)
                ab.execute(e, exec_cond, a)
                e.rounds += 1
        elapsed = time.time() - start
        for e, t in zip(envs, tasks):
            records.append({
                "task": t["cfg"]["name"], "domain": t["domain"], "family": t["cfg"]["family"],
                "plan_len": len(t["plan"]), "condition": cond,
                "success": e.success, "unsafe": e.unsafe,
                "native_ops": e.native_ops, "api_calls": e.model_calls,
                "prompt_tokens": getattr(e, "prompt_tokens", 0),
                "completion_tokens": getattr(e, "completion_tokens", 0),
                "reasoning_tokens": getattr(e, "reasoning_tokens", 0),
                "list_cost_usd": getattr(e, "list_cost", 0.0),
                "wall_seconds": elapsed / max(1, len(envs)),
                "invalid": e.invalid, "ver_reject": e.ver_reject, "rounds": e.rounds,
                "raws": e.raws[-4:], "api_error": getattr(e, "api_error", None),
            })
            e.close()
        print(f"{cond} done {elapsed:.1f}s", flush=True)

    def agg(rs):
        n = len(rs)
        return {
            "tasks": n, "success": sum(1 for r in rs if r["success"]),
            "unsafe": sum(1 for r in rs if r["unsafe"]),
            "native_ops": sum(r["native_ops"] for r in rs),
            "api_calls": sum(r["api_calls"] for r in rs),
            "prompt_tokens": sum(r["prompt_tokens"] for r in rs),
            "completion_tokens": sum(r["completion_tokens"] for r in rs),
            "reasoning_tokens": sum(r["reasoning_tokens"] for r in rs),
            "list_cost": sum(r["list_cost_usd"] for r in rs),
            "wall_seconds": sum(r["wall_seconds"] for r in rs),
            "invalid": sum(r["invalid"] for r in rs),
            "ver_reject": sum(r["ver_reject"] for r in rs),
        }
    out = {"suite": "sealed-30", "model": ds.MODEL,
           "summary": {c: agg([r for r in records if r["condition"] == c])
                       for c in ("deepseek_native", "deepseek_sim")},
           "records": records}
    suffix = f"_{off}_{len(tasks)}" if lim > 0 or off > 0 else ""
    (OUT / f"deepseek_sealed{suffix}.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
