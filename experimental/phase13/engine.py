"""Closed revision adapter. One session per immutable dependency snapshot.
Only the trusted harness may supply a step observation or a snapshot identity.
"""

from dataclasses import dataclass
from time import perf_counter_ns


@dataclass(frozen=True)
class Scope:
    environment: str
    episode: int
    version: int
    dependencies: tuple

    def __post_init__(self):
        if (
            type(self.environment) != str
            or not 0 < len(self.environment) <= 64
            or type(self.dependencies) != tuple
            or not 1 <= len(self.dependencies) <= 8
            or any(
                type(v) != int or not 0 <= v < 2**63
                for v in (self.episode, self.version, *self.dependencies)
            )
        ):
            raise ValueError("scope")


class Session:
    def __init__(
        self, scope, observe, *, reuse=True, project=True, compose=True, correct=True
    ):
        if type(scope) != Scope:
            raise ValueError("scope")
        self.scope = scope
        self.observe = observe
        self.reuse = reuse
        self.project = project
        self.compose = compose
        self.correct = correct
        self.table = {}
        self.live = list(range(17))
        self.calls = []
        self.invalid = False
        self.hits = self.lookup_ns = 0

    def acquire(self, x, tag, budget, current, cancel):
        if self.invalid or cancel() or current() != self.scope:
            return None
        key = (self.scope, "advance", 1, x, None if self.project else tag)
        t = perf_counter_ns()
        prior = self.table.get(key)
        self.lookup_ns += perf_counter_ns() - t
        if self.reuse and prior is not None:
            self.hits += 1
            return prior
        if len(self.calls) >= min(128, budget):
            return None
        t = perf_counter_ns()
        row = self.observe(x)
        elapsed = perf_counter_ns() - t
        if (
            type(row) != tuple
            or len(row) != 2
            or type(row[0]) != int
            or type(row[1]) != bool
            or row[0] != x + int(row[1])
            or row[0] > 16
            or current() != self.scope
            or cancel()
            or (prior is not None and prior != row)
            or len(self.table) >= 128
        ):
            self.invalid = True
            self.table.clear()
            return None
        before = len(self.live)
        if self.correct:
            self.live = [h for h in self.live if (x < h) == row[1]]
        self.calls.append((x, row, elapsed, before, len(self.live)))
        self.table[key] = row
        return row

    def learn(
        self,
        points,
        budget,
        current,
        cancel=lambda: False,
        rank=True,
        stop=True,
        costs=None,
    ):
        # Public monotone family. A counterexample can exhaust the entire family.
        if (
            type(points) not in (tuple, list, range)
            or len(points) > 17
            or any(type(x) != int or not 0 <= x < 16 for x in points)
        ):
            raise ValueError("points")
        pending = list(dict.fromkeys(points))
        while pending and len(self.calls) < budget and self.live:

            def gain(x):
                yes = sum(x < h for h in self.live)
                return yes * (len(self.live) - yes) / max(1, (costs or {}).get(x, 1))

            best = max(pending, key=gain)
            if stop and gain(best) == 0:
                break
            x = best if rank else pending[0]
            pending.remove(x)
            if self.acquire(x, 0, budget, current, cancel) is None:
                break

    def query(self, x, n, tag, budget, current, cancel=lambda: False, confirm=True):
        if (
            any(type(k) != int for k in (x, n, tag, budget))
            or not 0 <= x <= 16
            or not 1 <= n <= 3
            or not 0 <= tag <= 1024
            or self.invalid
            or current() != self.scope
            or cancel()
        ):
            return None, "UNKNOWN"
        for _ in range(n):
            if confirm:
                if n > 1 and not self.compose:
                    return None, "UNKNOWN"
                row = self.acquire(x, tag, budget, current, cancel)
                if row is None:
                    return None, "UNKNOWN"
            else:
                known = self.table.get(
                    (self.scope, "advance", 1, x, None if self.project else tag)
                )
                if known is not None and self.correct:
                    row = known
                    x, ok = row
                    if not ok:
                        break
                    continue
                if not self.live:
                    return None, "UNKNOWN"
                ok = x < self.live[len(self.live) // 2]
                row = (x + int(ok), ok)
            x, ok = row
            if not ok:
                break
        if current() != self.scope or cancel():
            return None, "UNKNOWN"
        return row, "VERIFIED" if confirm else "INFERRED"
