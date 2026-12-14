"""Shared metrics and IO utilities for the WorldCoder independent evaluation."""
import hashlib
import json
import math
import os
import platform
import resource
import statistics
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream" / "WorldCoder"
RESULTS = ROOT / "results"
TRACES = ROOT / "traces"
ENVS = ROOT / "environments"
REPORTS = ROOT / "reports"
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
    RESULTS.mkdir(parents=True, exist_ok=True)
    p = RESULTS / name
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str) + "\n")
    tmp.replace(p)
    return p


def load(name, default=None):
    p = RESULTS / name
    if not p.exists():
        return default
    return json.loads(p.read_text())


def save_trace(path, obj):
    p = TRACES / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str) + "\n")
    return p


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


def system_info():
    def sh(cmd):
        try:
            return subprocess.check_output(cmd, text=True).strip()
        except Exception:
            return None
    return dict(
        platform=platform.platform(), machine=platform.machine(),
        cpu=sh(["sysctl", "-n", "machdep.cpu.brand_string"]),
        memory_bytes=int(sh(["sysctl", "-n", "hw.memsize"]) or 0),
        python=sys.version, seed=SEED,
        run_id=os.environ.get("WC_EVAL_RUN_ID", str(uuid.uuid4())),
        time=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    )


def peak_rss_bytes():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def sha256_text(s):
    return hashlib.sha256(s.encode()).hexdigest()
