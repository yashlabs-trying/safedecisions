"""Evaluator-only isolated environment wrapper with optional custom late-trigger tick."""
from __future__ import annotations
from phase28.bench.run import Sandbox
from phase28.bench import worlds as W

class EvalEnv(Sandbox):
    def __init__(self, world, tickfn=None):
        super().__init__(world)
        self.tickfn = tickfn or W.tick
    def try_step(self, token, label):
        if self.closed or len(self.edges) >= 100:
            raise RuntimeError('test-time access or query budget exceeded')
        action = self.labels().index(label)
        z = self.tickfn(self.world, self.nodes[token[0]], action)
        self.nodes.append(z)
        self.edges.append([token[0], action, z[0]])
        return (len(self.edges),), True
