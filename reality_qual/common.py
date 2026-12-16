"""REALITY-QUAL shared utilities. Independent evaluation harness for SafeDecisions."""
import json, os, platform, resource, statistics, subprocess, sys, time, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RQ = ROOT / "reality_qual"
REPORTS = ROOT / "reports"
DATA = ROOT / "data"
DRIVER = RQ / "rust_driver/target/release/rq_driver"
BIN = ROOT / "target/release/safedecisions"
MODEL15 = ROOT / "target/p15/model15"
PY = sys.executable
SEED = 20261214


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [max(0.0, c - h), min(1.0, c + h)]


def pct(k, n):
    return None if n == 0 else 100.0 * k / n


def save(name, obj):
    DATA.mkdir(parents=True, exist_ok=True)
    p = DATA / name
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str) + "\n")
    tmp.replace(p)
    return p


def load(name, default=None):
    p = DATA / name
    if not p.exists():
        return default
    return json.loads(p.read_text())


class Driver:
    def __init__(self, path=None):
        self.path = str(path or DRIVER)
        self.proc = subprocess.Popen(
            [self.path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1,
        )

    def request(self, obj, timeout=30):
        if not self.proc or self.proc.poll() is not None:
            raise RuntimeError("driver not running: " + (self.proc.stderr.read() if self.proc else ""))
        self.proc.stdin.write(json.dumps(obj, separators=(",", ":")) + "\n")
        self.proc.stdin.flush()
        # The driver answers one line per request. Readline is bounded by the
        # experiment timeout externally; requests are small and deterministic.
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("driver closed: " + self.proc.stderr.read())
        return json.loads(line)

    def close(self):
        if self.proc and self.proc.poll() is None:
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()


def run_cmd(cmd, timeout=30, cwd=None, input_bytes=None, env=None):
    t0 = time.perf_counter()
    try:
        p = subprocess.run(cmd, cwd=cwd or ROOT, input=input_bytes, capture_output=True,
                           timeout=timeout, env=env)
        return dict(returncode=p.returncode, stdout=p.stdout, stderr=p.stderr,
                    timed_out=False, seconds=time.perf_counter() - t0)
    except subprocess.TimeoutExpired as e:
        return dict(returncode=None, stdout=e.stdout or b"", stderr=e.stderr or b"",
                    timed_out=True, seconds=time.perf_counter() - t0)


def system_info():
    try:
        cpu = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
    except Exception:
        cpu = platform.processor()
    try:
        mem = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip())
    except Exception:
        mem = None
    return dict(platform=platform.platform(), machine=platform.machine(), cpu=cpu,
                memory_bytes=mem, python=sys.version, seed=SEED,
                run_id=os.environ.get("RQ_RUN_ID", str(uuid.uuid4())))


def stats(vals):
    vals = sorted(float(v) for v in vals if v is not None)
    if not vals:
        return dict(n=0)
    def q(p):
        if len(vals) == 1:
            return vals[0]
        i = (len(vals) - 1) * p
        lo, hi = int(i), min(int(i) + 1, len(vals) - 1)
        return vals[lo] * (hi - i) + vals[hi] * (i - lo)
    return dict(n=len(vals), min=vals[0], p50=q(.5), p95=q(.95), p99=q(.99),
                max=vals[-1], mean=sum(vals) / len(vals))


def git_info(root=None):
    root = str(root or ROOT)
    def g(*a):
        return subprocess.check_output(["git", "-C", root, *a], text=True).strip()
    try:
        return dict(commit=g("rev-parse", "HEAD"), branch=g("rev-parse", "--abbrev-ref", "HEAD"),
                    status=g("status", "--porcelain"), remote_head=g("rev-parse", "origin/main") if False else None)
    except Exception as e:
        return dict(error=str(e))
