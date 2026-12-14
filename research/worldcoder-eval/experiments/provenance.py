"""Record provenance, upstream commit/license, provider audit and resource context."""
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
UP = ROOT / "upstream" / "WorldCoder"
SD_WORKTREE = ROOT.parent.parent
SD_MAIN = Path.home() / "reality-qual-20261214" / "safedecisions"


def sh(cmd, cwd=None):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=30)
        return {"rc": p.returncode, "stdout": p.stdout.strip()[:4000], "stderr": p.stderr.strip()[:1000]}
    except Exception as e:
        return {"rc": None, "error": str(e)}


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    out = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    out["safe_decisions"] = {
        "start_commit": "1da5337d85afa272182e8027dfb10b032b4d97ca",
        "worktree_branch": sh(["git", "rev-parse", "--abbrev-ref", "HEAD"], str(SD_WORKTREE)),
        "worktree_head": sh(["git", "log", "-1", "--format=%H %ci %s"], str(SD_WORKTREE)),
        "main_repo_head": sh(["git", "log", "-1", "--format=%H %ci %s"], str(SD_MAIN)),
        "main_repo_status": sh(["git", "status", "--porcelain"], str(SD_MAIN)),
        "worktree_list": sh(["git", "worktree", "list"], str(SD_MAIN)),
        "worktree_status": sh(["git", "status", "--porcelain"], str(SD_WORKTREE)),
    }
    out["worldcoder_upstream"] = {
        "url": "https://github.com/haotang1995/WorldCoder",
        "commit": sh(["git", "rev-parse", "HEAD"], str(UP))["stdout"],
        "commit_full": sh(["git", "log", "-1", "--format=%H %ci %an %s"], str(UP))["stdout"],
        "license": (UP / "LICENSE").read_text()[:2000] if (UP / "LICENSE").exists() else None,
        "license_type": "MIT",
        "license_sha256": sha256_file(UP / "LICENSE"),
        "requirements_path": str(UP / "requirements.txt"),
        "requirements_sha256": sha256_file(UP / "requirements.txt"),
        "git_status": sh(["git", "status", "--porcelain"], str(UP)),
        "source_files": len(list((UP / "worldcoder").rglob("*.py"))),
        "source_lines": sum(len(p.read_text(errors="replace").splitlines()) for p in (UP / "worldcoder").rglob("*.py")),
    }
    out["paper_and_project"] = {
        "paper": "https://arxiv.org/abs/2402.12275",
        "project": "https://haotang1995.github.io/projects/worldcoder",
    }
    out["frozen_sources"] = {
        "sha256sums_file": (ROOT / "environments" / "frozen_sources.sha256").read_text(),
        "reality_qual_worlds_sha256": sha256_file(ROOT / "environments" / "frozen_reality_qual_worlds.py"),
        "environment_suite_sha256": sha256_file(ROOT / "environments" / "frozen_environment_suite.json"),
        "copied_from_commit": "1da5337d85afa272182e8027dfb10b032b4d97ca",
        "suite36_cases": 36,
        "suite36_families": ["filesystem", "git_repository", "sqlite_database", "software_python", "infrastructure", "distributed_workflow"],
    }
    out["runtime"] = {
        "system": {k: v for k, v in __import__("harness.common", fromlist=["system_info"]).system_info().items()},
        "venv_python": sys.version,
        "python_executable": sys.executable,
        "pip_freeze": sh([sys.executable, "-m", "pip", "freeze"]).get("stdout", "").splitlines(),
        "official_requirements_install": {
            "command": "pip install -r upstream/WorldCoder/requirements.txt",
            "result": "FAILED at visdom==0.2.4 (ModuleNotFoundError: pkg_resources during build backend); core WorldCoder dependencies installed separately.",
            "core_install_success": True,
            "core_packages": ["numpy==1.26.4", "gymnasium==0.29.1", "minigrid==2.3.1", "gym==0.26.2", "gym-sokoban==0.0.6",
                              "openai==1.17.1", "httpx==0.27.0", "httpcore==1.0.5", "pydantic==2.7.0",
                              "sqlalchemy==2.0.29", "dill==0.3.8", "tiktoken==0.6.0", "nltk==3.8.1",
                              "python-git-info==0.8.3", "pyflakes==3.2.0", "matplotlib==3.8.4",
                              "pillow==10.3.0", "pygame==2.5.2", "scipy==1.13.0"],
        },
    }
    # Provider audit (never print secret values)
    env_keys = [k for k in os.environ if any(t in k.upper() for t in ("API_KEY", "TOKEN", "SECRET", "PASSWORD", "OPENAI", "ANTHROPIC", "GEMINI", "OLLAMA", "OPENROUTER", "DEEPSEEK"))]
    codex_auth = Path.home() / ".codex" / "auth.json"
    out["provider_audit"] = {
        "environment_secret_variable_names": sorted(env_keys),
        "codex_subscription_auth_present": codex_auth.exists(),
        "codex_auth_used": False,
        "reason_codex_not_used": "Subscription credential present but not exposed as an OpenAI API key; not authorized/needed; local Ollama used at $0 API.",
        "ollama_server": "http://localhost:11434 (local daemon)",
        "ollama_models_available": ["qwen2.5-coder:1.5b", "qwen2.5-coder:7b"],
        "worldcoder_provider_compatibility": "WorldCoder hardcodes OpenAI() with gpt-4 default and logit_bias; OpenAI-compatible local Ollama endpoint works when OPENAI_BASE_URL points to local server and model name is overridden. WorldCoder does not natively support arbitrary subscription/local providers.",
        "experimental_shim": "harness/llm_shim.py (localhost OpenAI-compatible proxy -> Ollama, strips unsupported logit_bias, optional max_tokens and hard request cap, logs every call). Experimental provider bridge, not upstream.",
        "max_tokens_cap": 1400,
        "global_request_cap": 500,
        "paid_api_cost_usd": 0.0,
        "tokens_source": "Ollama usage fields logged by shim and upstream LLM tracker",
    }
    # setup logs
    setup_dir = ROOT / "traces" / "setup"
    setup_dir.mkdir(parents=True, exist_ok=True)
    for src, dst in [("/tmp/wc_pip_install.log", "pip_full_requirements.log"),
                     ("/tmp/wc_pip_core.log", "pip_core_install.log"),
                     ("/tmp/ollama_pull_1.5b.log", "ollama_pull_1.5b.log"),
                     ("/tmp/ollama_pull_7b.log", "ollama_pull_7b.log"),
                     ("/tmp/wc_llm_calls.jsonl", "shim_calls_snapshot.jsonl")]:
        try:
            if Path(src).exists():
                shutil.copyfile(src, setup_dir / dst)
        except Exception:
            pass
    out["workspace"] = {
        "root": str(ROOT),
        "structure": sorted([p.name for p in ROOT.iterdir() if p.is_dir()]),
        "files": {d: len(list((ROOT / d).rglob("*"))) for d in ["harness", "environments", "experiments", "results", "traces", "reports"]},
        "no_production_integration": True,
        "no_push_or_publish": True,
        "no_main_or_phase15_modification": True,
        "no_simulation_core_modification": True,
    }
    (ROOT / "results" / "provenance.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("runtime", "provider_audit")}, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
