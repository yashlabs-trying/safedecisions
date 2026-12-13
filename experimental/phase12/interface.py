"""Experience boundary. Model evidence never implies permission to act externally."""

import time

from discovery import UNKNOWN
from language import digest


class Episode:
    def __init__(self, model, x, goal, runtime=None):
        if runtime is not None and runtime.model is not model:
            raise ValueError("foreign model")
        self.model = model
        self.runtime = runtime
        self.root = tuple(x)
        self.goal = dict(goal)
        self.reset()

    def reset(self):
        self.generation = len(self.model.audit)
        self.x = self.root
        self.evidence = True
        self.rows = []
        return self.x

    def observe(self):
        return self.x

    def available(self):
        return {a: self.model.predict(self.x, a)[1] for a in self.model.live}

    def fork(self):
        other = Episode(self.model, self.root, self.goal, self.runtime)
        other.generation = self.generation
        other.x, other.evidence, other.rows = self.x, self.evidence, list(self.rows)
        return other

    def step(self, a):
        if self.generation != len(self.model.audit):
            raise ValueError("reset after evidence change")
        if len(self.rows) >= 64:
            raise ValueError("step limit")
        start = time.perf_counter_ns()
        confidence = None
        if self.runtime is None:
            y, state, level = self.model.predict(self.x, a)
        else:
            event = self.runtime.query(self.x, a)
            y, state, level, confidence = (
                event[k] for k in ("predicted", "status", "level", "confidence")
            )
        self.evidence &= state == "VERIFIED"
        before = self.x
        if y not in (None, UNKNOWN):
            self.x = y
        reached = all(
            dict(zip(self.model.s["fields"], self.x))[k] == v for k, v in self.goal.items()
        )
        row = {
            "source": "simulated",
            "version": digest([self.model.s, self.model.audit]),
            "action": a,
            "before": before,
            "after": self.x,
            "success": None if y == UNKNOWN else y is not None,
            "status": state,
            "confidence": confidence,
            "level": level,
            "trajectory_verified": self.evidence,
            "modeled_reward": int(reached) if self.evidence else None,
            "training_reward": None,
            "cost_ns": time.perf_counter_ns() - start,
        }
        self.rows.append(row)
        return row

    def export(self, verified_only=True):
        if self.generation != len(self.model.audit):
            raise ValueError("stale episode")
        if verified_only and not self.evidence:
            raise ValueError("uncertain trajectory")
        return [dict(row) for row in self.rows]


def verified_reward(record, actual, goal):
    """Require independent final readback. The caller supplies trusted observations."""
    if not record["trajectory_verified"] or tuple(actual) != tuple(record["after"]):
        raise ValueError("insufficient evidence")
    return dict(record, source="independently_replayed", training_reward=int(goal(tuple(actual))))
