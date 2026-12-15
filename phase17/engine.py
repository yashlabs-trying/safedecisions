"""Thin process wrapper around the existing Rust Graph IR simulation core.

Phase 17 adds no transition semantics here: it serializes a compiled Graph IR domain
and consumes results from the unchanged SafeDecisions library via the Phase 17
qualification example binary.
"""

from __future__ import annotations

import json
import os
import select
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


REPO = Path(__file__).resolve().parent.parent
DEFAULT_DRIVER = REPO / "target" / "release" / "examples" / "phase17_driver"


class NativeDriver:
    def __init__(self, path: Optional[Path] = None):
        self.path = str(path or os.environ.get("SD17_DRIVER") or DEFAULT_DRIVER)
        if not Path(self.path).exists():
            raise FileNotFoundError(
                f"phase17 driver not built at {self.path}; run cargo build --release --locked --example phase17_driver"
            )
        self.proc = subprocess.Popen(
            [self.path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1
        )
        self.requests = 0
        self.total_wall = 0.0

    def request(self, obj: Dict[str, Any], timeout: float = 60.0) -> Dict[str, Any]:
        if self.proc.poll() is not None:
            raise RuntimeError(f"driver exited: {self.proc.stderr.read()}")
        line = json.dumps(obj, separators=(",", ":"))
        t0 = time.perf_counter()
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()
        self.requests += 1
        if not select.select([self.proc.stdout], [], [], timeout)[0]:
            raise TimeoutError("native driver timeout")
        raw = self.proc.stdout.readline()
        if not raw:
            raise RuntimeError(f"driver closed: {self.proc.stderr.read()}")
        self.total_wall += time.perf_counter() - t0
        return json.loads(raw)

    def compile(self, domain: Dict[str, Any]) -> Dict[str, Any]:
        return self.request({"op": "compile", "domain": domain})

    def run(self, domain: Dict[str, Any], trajectory: Sequence[str], engine: str = "incremental") -> Dict[str, Any]:
        return self.request({"op": "run", "domain": domain, "trajectory": list(trajectory), "engine": engine})

    def plan(self, domain: Dict[str, Any], horizon: int = 12, max_expansions: int = 4096) -> Dict[str, Any]:
        return self.request({"op": "plan", "domain": domain, "horizon": horizon, "max_expansions": max_expansions})

    def close(self):
        if self.proc.poll() is None:
            try:
                self.proc.stdin.close()
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()
