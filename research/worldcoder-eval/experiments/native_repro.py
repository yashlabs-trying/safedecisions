"""Native WorldCoder reproduction: documented command check + bounded MiniGrid runs.

Uses an isolated local Ollama shim with a hard request cap. No full 500-request run.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream" / "WorldCoder"
TRACE = ROOT / "traces" / "native_repro"
RUNS = ROOT / "experiments" / "native_runs"
RESULTS = ROOT / "results"

VENV_PY = Path(sys.executable)


def start_shim(port, log_path, max_tokens=1400, global_max=8):
    env = dict(os.environ)
    env.update({"WC_SHIM_PORT": str(port), "WC_MAX_TOKENS": str(max_tokens),
                "WC_GLOBAL_MAX_REQUESTS": str(global_max), "WC_SHIM_LOG": str(log_path)})
    proc = subprocess.Popen([str(VENV_PY), str(ROOT / "harness" / "llm_shim.py")],
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    time.sleep(1.0)
    return proc


def run_cli(args, port, timeout=240):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(UPSTREAM)
    env["OPENAI_BASE_URL"] = f"http://127.0.0.1:{port}/v1"
    env["OPENAI_API_KEY"] = "local-ollama-no-secret"
    cmd = [str(VENV_PY), "-m", "worldcoder.learn"] + args
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=str(RUNS), env=env, capture_output=True, text=True, timeout=timeout)
        return {"cmd": " ".join(cmd), "returncode": p.returncode, "timed_out": False,
                "elapsed_sec": time.time() - t0, "stdout": p.stdout[-12000:], "stderr": p.stderr[-4000:]}
    except subprocess.TimeoutExpired as e:
        return {"cmd": " ".join(cmd), "returncode": None, "timed_out": True,
                "elapsed_sec": time.time() - t0, "stdout": (e.stdout or "")[-4000:] if isinstance(e.stdout, str) else "",
                "stderr": (e.stderr or "")[-4000:] if isinstance(e.stderr, str) else ""}


def newest_output_dir(before):
    base = RUNS / "experiment_outputs"
    if not base.exists():
        return None
    dirs = [p for p in base.rglob("hyper_parameters.json")]
    dirs = [p.parent for p in dirs if p.stat().st_mtime > before]
    if not dirs:
        return None
    return max(dirs, key=lambda p: p.stat().st_mtime)


def parse_log(log_text):
    return {
        "learn_steps": log_text.count("learn at step"),
        "learn_by_planning_calls": log_text.count("learn_by_planning"),
        "world_model_dumps": log_text.count("world model dumped"),
        "evaluations": log_text.count("Evaluating code using experiences"),
        "planning_attempts": log_text.count("successfully planned") + log_text.count("planning failed"),
        "new_llm_request_markers": log_text.count("new LLM request"),
        "random_actions": log_text.count("random action"),
        "max_requests_stop": "Reached the maximum number of LLM requests" in log_text,
    }


def main():
    TRACE.mkdir(parents=True, exist_ok=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    out = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z")}

    # 1. Documented sokoban command (tiny cap) - expected to reveal CLI/env support status
    t_before = time.time()
    s_log = TRACE / "sokoban_cli.jsonl"
    shim = start_shim(8097, s_log, max_tokens=64, global_max=0)
    try:
        r = run_cli(["--env", "sokoban", "--seed", "0", "--max_llm_requests", "1",
                     "--episodes", "1", "--length", "1", "--no_curri"], 8097, timeout=60)
    finally:
        shim.terminate()
        try:
            shim.wait(timeout=5)
        except Exception:
            shim.kill()
    out["documented_sokoban_command"] = r
    (TRACE / "sokoban_cli_stdout.txt").write_text(r["stdout"])
    (TRACE / "sokoban_cli_stderr.txt").write_text(r["stderr"])
    print("[native] sokoban rc=", r["returncode"], "stderr tail:", r["stderr"][-300:].replace("\n", " | "), flush=True)

    # 2. Minimal native MiniGrid run (no plan objective, hard 6-request cap)
    for label, extra_args, cap in [
        ("minigrid_minimal", ["--no_plan_obj_flag"], 6),
        ("minigrid_default_plan_obj", [], 8),
    ]:
        log_path = TRACE / f"{label}_llm.jsonl"
        shim = start_shim(8098, log_path, max_tokens=1400, global_max=cap)
        t_before = time.time()
        args = ["--env", "minigrid", "--env_name_list", "MiniGrid-Empty-5x5-v0", "--no_curri",
                "--seed", "0", "--length", "8", "--episodes", "1", "--max_llm_requests", str(cap),
                "--llm_max_step_num", "1", "--minimum_buffer_size", "2",
                "--llm_model_name", "qwen2.5-coder:1.5b", "--planner-budget", "80",
                "--planner-max-depth", "3", "--synthesis_budget", "45"] + extra_args
        try:
            r = run_cli(args, 8098, timeout=240)
        finally:
            time.sleep(0.5)
            shim.terminate()
            try:
                shim.wait(timeout=5)
            except Exception:
                shim.kill()
        ldir = newest_output_dir(t_before)
        rec = {"run": r, "output_dir": str(ldir) if ldir else None}
        llm_log = []
        if log_path.exists():
            llm_log = [json.loads(l) for l in log_path.read_text().splitlines() if l.strip()]
        rec["llm_calls"] = len(llm_log)
        rec["llm_tokens"] = {"prompt": sum(x.get("prompt_tokens") or 0 for x in llm_log),
                             "completion": sum(x.get("completion_tokens") or 0 for x in llm_log),
                             "total": sum(x.get("total_tokens") or 0 for x in llm_log)}
        rec["llm_elapsed_sec"] = sum(x.get("elapsed_sec") or 0 for x in llm_log)
        log_txt = ""
        if ldir:
            for fn in ("log.txt",):
                p = ldir / fn
                if p.exists():
                    log_txt = p.read_text(errors="replace")
        rec["log_stats"] = parse_log(log_txt)
        # Copy generated world models and logs
        if ldir:
            dest = TRACE / label
            dest.mkdir(parents=True, exist_ok=True)
            for p in ldir.rglob("*"):
                if p.is_file() and p.suffix in (".py", ".json", ".txt", ".dill", ".pkl"):
                    rel = p.relative_to(ldir)
                    if "gameplay" in rel.parts and p.suffix == ".json":
                        continue
                    q = dest / rel
                    q.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        shutil.copyfile(p, q)
                    except Exception:
                        pass
            rec["world_models"] = [str(p.relative_to(TRACE)) for p in dest.rglob("*") if p.is_file()][:40] if dest.exists() else []
        rec["llm_call_log_path"] = str(log_path)
        out[label] = rec
        (TRACE / f"{label}_stdout.txt").write_text(r["stdout"])
        (TRACE / f"{label}_stderr.txt").write_text(r["stderr"])
        print(f"[native] {label} rc={r.get('returncode')} timed_out={r.get('timed_out')} calls={rec['llm_calls']} "
              f"tokens={rec['llm_tokens']['total']} log={rec['log_stats']}", flush=True)
        (RESULTS / "native_reproduction.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    (RESULTS / "native_reproduction.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk not in ("run", "world_models")} for k, v in out.items() if isinstance(v, dict) and "llm_calls" in v}, indent=1, default=str))


if __name__ == "__main__":
    main()
