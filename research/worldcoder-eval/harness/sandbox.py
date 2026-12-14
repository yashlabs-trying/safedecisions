"""Disposable resource-limited subprocess sandbox for executing generated Python models."""
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream" / "WorldCoder"
WORKER = Path(__file__).resolve().parent / "_sandbox_worker.py"

DANGEROUS_NAMES = {"open", "exec", "eval", "compile", "__import__", "input", "globals",
                   "locals", "vars", "getattr", "setattr", "delattr", "breakpoint",
                   "memoryview", "help", "exit", "quit"}
DANGEROUS_MODULES = {"os", "sys", "subprocess", "socket", "pathlib", "shutil", "requests",
                     "urllib", "http", "ctypes", "importlib", "builtins", "pickle", "marshal"}


def audit_python(code, allow_imports=False):
    """Static reject of imports, filesystem/network/credential access and introspection."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"syntax error: {e}"]
    issues = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if not allow_imports:
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else [str(node.module)]
                issues.append("import not allowed: " + ",".join(str(n) for n in names))
        elif isinstance(node, ast.Name) and (node.id in DANGEROUS_NAMES or node.id.startswith("__")):
            issues.append(f"dangerous name: {node.id}")
        elif isinstance(node, ast.Attribute) and (node.attr.startswith("__") or node.attr in DANGEROUS_NAMES):
            issues.append(f"dangerous attribute: {node.attr}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in DANGEROUS_NAMES:
            issues.append(f"dangerous call: {node.func.id}")
    return issues


def _sandbox_exec_available():
    return shutil.which("sandbox-exec") is not None


def _run(payload, timeout=30, memory_gb=3, use_os_sandbox=True):
    tmp = Path(tempfile.mkdtemp(prefix="wc_sandbox_"))
    env = {
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "PYTHONPATH": f"{UPSTREAM}",
        "HOME": str(tmp),
        "TMPDIR": str(tmp),
        "LC_ALL": "C",
        "PYTHONNOUSERSITE": "1",
        "OPENAI_API_KEY": "",
        "OPENAI_BASE_URL": "",
    }
    py = sys.executable
    # Copy the worker into the disposable temp dir so the sandboxed process needs no
    # read access to the evaluation workspace (which holds frozen ground truth).
    shutil.copyfile(WORKER, tmp / "worker.py")
    proc_cmd = [py, str(tmp / "worker.py")]
    if use_os_sandbox and _sandbox_exec_available():
        # Allow normal process/IO behavior, deny network, deny all reads of the user's home
        # (credentials, shell history, unrelated files) except the Python venv + upstream
        # code, and deny writes outside the disposable temp dir.
        venv = str(Path(sys.executable).resolve().parent.parent)
        home = str(Path.home())
        secrets = [
            ".ssh", ".codex", ".config", ".claude", ".claude-omniroute", ".copilot", ".omniroute",
            ".ollama", ".aws", ".kube", ".gnupg", ".docker", ".netrc", ".git-credentials",
            ".zsh_history", ".zsh_sessions", ".cache", ".local", ".rustup", ".cargo", ".npm",
            ".brew", ".matplotlib", "Library/Keychains",
        ]
        extra_denies = [str(ROOT / d) for d in ("environments", "harness", "results", "traces", "reports", "experiments")]
        extra_denies += [str(Path(home) / d) for d in ("reality-qual-20261214", "schema-research-20261214", "aalpy-research-20261214", "Documents", "Desktop", "Downloads")]
        deny_reads = " ".join(f"(subpath \"{home}/{s}\")" for s in secrets) + " " + " ".join(f"(subpath \"{d}\")" for d in extra_denies)
        profile = (
            "(version 1)(allow default)(deny network*)"
            f"(deny file-read* {deny_reads})"
            f"(deny file-write* (subpath \"{home}\"))"
            f"(allow file-write* (subpath \"{tmp}\"))"
        )
        proc_cmd = ["sandbox-exec", "-p", profile] + proc_cmd

    def limits():
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_CPU, (max(2, int(timeout)), max(2, int(timeout)) + 1))
            resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
            resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
            mem = int(memory_gb * 1024 ** 3)
            resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        except Exception:
            pass

    t0 = time.perf_counter()
    try:
        p = subprocess.run(proc_cmd, input=json.dumps(payload).encode(), capture_output=True,
                           timeout=timeout, cwd=str(tmp), env=env, preexec_fn=limits,
                           start_new_session=True)
        elapsed = time.perf_counter() - t0
        out = p.stdout.decode(errors="replace").strip()
        err = p.stderr.decode(errors="replace")[-2000:]
        try:
            res = json.loads(out.splitlines()[-1]) if out else {"ok": False, "error": "empty output"}
        except Exception:
            res = {"ok": False, "error": "unparseable worker output", "stdout": out[-1000:], "stderr": err}
        res["sandbox"] = {
            "os_sandbox": bool(use_os_sandbox and _sandbox_exec_available()),
            "returncode": p.returncode, "elapsed_sec": elapsed,
            "stdout_tail": out[-500:], "stderr_tail": err,
        }
        return res
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "sandbox timeout", "sandbox": {"os_sandbox": bool(use_os_sandbox and _sandbox_exec_available()), "elapsed_sec": time.perf_counter() - t0}}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _base_payload(op, family, transit_code, reward_code, mission, schema=None, key_types=None, actions=None):
    if schema is None:
        from environments.suite36 import SCHEMA, KEY_TYPES, make_actions
        schema = SCHEMA[family]
        key_types = KEY_TYPES[family]
        actions = make_actions(family)
    return {
        "op": op, "family": family, "upstream": str(UPSTREAM),
        "schema": schema, "key_types": key_types,
        "actions": actions, "mission": mission,
        "transit_code": transit_code, "reward_code": reward_code,
    }


def predict_queries(family, transit_code, reward_code, mission, queries, timeout=30):
    issues = audit_python(transit_code) + audit_python(reward_code)
    if issues:
        return {"ok": False, "error": "sandbox audit rejected code: " + "; ".join(issues),
                "audit_issues": issues, "predictions": [{"ok": False, "error": "audit rejected"} for _ in queries]}
    payload = _base_payload("predict", family, transit_code, reward_code, mission)
    payload["queries"] = queries
    return _run(payload, timeout=timeout)


def predict_queries_generic(family, schema, key_types, actions, transit_code, reward_code, mission, queries, timeout=30):
    issues = audit_python(transit_code) + audit_python(reward_code)
    if issues:
        return {"ok": False, "error": "sandbox audit rejected code: " + "; ".join(issues),
                "audit_issues": issues, "predictions": [{"ok": False, "error": "audit rejected"} for _ in queries]}
    payload = _base_payload("predict", family, transit_code, reward_code, mission,
                            schema=schema, key_types=key_types, actions=actions)
    payload["queries"] = queries
    return _run(payload, timeout=timeout)


def rollout_model(family, transit_code, reward_code, mission, initial_state, actions, timeout=60):
    issues = audit_python(transit_code) + audit_python(reward_code)
    if issues:
        return {"ok": False, "error": "sandbox audit rejected code: " + "; ".join(issues), "audit_issues": issues}
    payload = _base_payload("rollout", family, transit_code, reward_code, mission)
    payload["initial_state"] = initial_state
    payload["actions"] = actions
    return _run(payload, timeout=timeout, memory_gb=4)
