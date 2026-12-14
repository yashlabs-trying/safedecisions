"""Minimal Codex CLI client for independent Schema-style model synthesis calls."""
import json, os, re, shutil, subprocess, tempfile, time, uuid
from pathlib import Path

CODEX_EXE = "/Users/harshvardhansinghshekhawat/schema-research-20261214/bin/codex"

class CodexClient:
    def __init__(self, model="gpt-6.3-astra", reasoning="low", base_dir=None):
        self.model = model; self.reasoning = reasoning
        self.base = Path(base_dir or "/Users/harshvardhansinghshekhawat/schema-research-20261214/schema-eval-codex-tmp")
        self.base.mkdir(parents=True, exist_ok=True)
        self.home = Path(tempfile.mkdtemp(prefix="codex_home_", dir=self.base))
        self.cwd = Path(tempfile.mkdtemp(prefix="codex_cwd_", dir=self.base))
        src = Path.home()/".codex/auth.json"
        if src.is_file():
            shutil.copy2(src, self.home/"auth.json")
        (self.home/"config.toml").write_text(
            f'model = "{model}"\napproval_policy = "never"\nweb_search = "disabled"\n\n'
            '[features]\nshell_tool = false\nunified_exec = false\nplugins = false\n'
            'image_generation = false\napps = false\nmulti_agent = false\ngoals = false\n\n'
            '[tools]\nview_image = false\napply_patch = false\n', encoding="utf-8")
        self.calls = 0
    def run(self, prompt, timeout=120):
        self.calls += 1
        env = dict(os.environ)
        env["CODEX_HOME"] = str(self.home)
        env["RUST_LOG"] = "error"
        for k in ("OPENAI_API_KEY","CODEX_API_KEY","OPENAI_BASE_URL"):
            env.pop(k, None)
        cmd = [CODEX_EXE, "-m", self.model]
        if self.reasoning:
            cmd += ["-c", f"model_reasoning_effort={self.reasoning}"]
        cmd += ["--disable", "shell_tool", "--disable", "plugins", "exec", "--json", "--color", "never",
                "--skip-git-repo-check", "-s", "read-only", "--cd", str(self.cwd), "-"]
        t0 = time.time()
        try:
            p = subprocess.run(cmd, input=prompt, text=True, capture_output=True, cwd=str(self.cwd), env=env, timeout=timeout)
            rc = p.returncode; out = p.stdout; err = p.stderr; timed_out = False
        except subprocess.TimeoutExpired as e:
            rc = None; out = e.stdout if isinstance(e.stdout,str) else ((e.stdout or b'').decode()); err = e.stderr if isinstance(e.stderr,str) else ((e.stderr or b'').decode()); timed_out = True
        usage = {"input_tokens":0,"cached_input_tokens":0,"output_tokens":0,"reasoning_output_tokens":0,"turns":0}
        final = ""
        for line in out.splitlines():
            try: ev = json.loads(line)
            except Exception: continue
            if ev.get("type") == "turn.completed":
                u = ev.get("usage") or {}; usage["turns"] += 1
                for k in usage:
                    if k != "turns": usage[k] += int(u.get(k,0) or 0)
            elif ev.get("type") == "item.completed":
                item = ev.get("item") or {}
                if item.get("type") == "agent_message": final = item.get("text","")
        return dict(ok=(not timed_out and rc == 0), returncode=rc, timed_out=timed_out, wall=time.time()-t0,
                    final=final, usage=usage, stderr_tail="\n".join(err.splitlines()[-5:]),
                    stdout_lines=len(out.splitlines()))
    def close(self):
        # Remove copied credentials and transient CLI state; never commit this directory.
        shutil.rmtree(self.home, ignore_errors=True)
        shutil.rmtree(self.cwd, ignore_errors=True)

def parse_json_payload(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text); text = re.sub(r"\s*```$", "", text)
    try: return json.loads(text)
    except Exception: pass
    a = text.find("{"); b = text.rfind("}")
    if a >= 0 and b > a:
        try: return json.loads(text[a:b+1])
        except Exception: pass
    raise ValueError("no JSON object in model response")
