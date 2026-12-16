"""Phase31 isolated env dispatching existing Phase28 worlds plus new Phase31 family worlds."""
from __future__ import annotations
from phase30.env import IsolatedEnv
from phase31.fresh_worlds import tick31

class Phase31Env(IsolatedEnv):
    def clone(self):
        return Phase31Env(self._world, self.limit, _clone=self)
    def try_step(self, token, label):
        if self.closed: raise RuntimeError("closed environment")
        if len(self.edges) >= self.limit: raise RuntimeError("action limit exceeded")
        action = self._labels.index(label)
        parent = token[0]
        nxt = tick31(self._world, self.nodes[parent], action)
        self.nodes.append(tuple(nxt))
        child = len(self.nodes) - 1
        self.edges.append([parent, action, nxt[0]])
        self.parents.append(parent); self.in_actions.append(action)
        self._hist[child] = self._hist[parent] + (action,)
        self._child.setdefault(parent, {})[action] = child
        return (child,), True
