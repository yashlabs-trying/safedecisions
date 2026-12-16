"""Isolated real-environment adapter for Phase30 verification.

Snapshot/restore by opaque node tokens is free.  Every real transition in
try_step charges one action.  The verifier receives only public tokens,
observations, labels and evidence histories; hidden generator state is kept
inside this object and the evaluator.
"""
from __future__ import annotations
from phase28.bench import worlds as W


class IsolatedEnv:
    capabilities = {"inspect": True, "observe": True, "execute": True,
                    "reset": True, "snapshot": True, "restore": True}

    def __init__(self, world, limit=100, *, _clone=None):
        self._world = world
        self.limit = int(limit)
        self._labels = ("a", "b", "c", "d")
        self.closed = False
        if _clone is None:
            self.nodes = [tuple(world["init"])]
            self.edges = []          # [parent_node_id, action_int, output]
            self.parents = [None]
            self.in_actions = [None]
            self._hist = {0: ()}
            self._child = {}
        else:
            self.nodes = list(_clone.nodes)
            self.edges = [list(e) for e in _clone.edges]
            self.parents = list(_clone.parents)
            self.in_actions = list(_clone.in_actions)
            self._hist = dict(_clone._hist)
            self._child = {k: dict(v) for k, v in _clone._child.items()}

    def clone(self):
        return IsolatedEnv(self._world, self.limit, _clone=self)

    def labels(self):
        return list(self._labels)

    def initial(self):
        return (0,)

    def observe_state(self, token):
        return (self.nodes[token[0]][0],)

    def reward(self, state):
        return 0

    def terminated(self, state):
        return False

    def invariants(self, state):
        return ()

    def try_step(self, token, label):
        if self.closed:
            raise RuntimeError("closed environment")
        if len(self.edges) >= self.limit:
            raise RuntimeError("action limit exceeded")
        action = self._labels.index(label)
        parent = token[0]
        nxt = W.tick(self._world, self.nodes[parent], action)
        self.nodes.append(tuple(nxt))
        child = len(self.nodes) - 1
        self.edges.append([parent, action, nxt[0]])
        self.parents.append(parent)
        self.in_actions.append(action)
        self._hist[child] = self._hist[parent] + (action,)
        self._child.setdefault(parent, {})[action] = child
        return (child,), True

    def snapshot(self, token):
        """Free opaque snapshot restore token."""
        return token

    def restore(self, token):
        """Free restore; returns the snapshot token."""
        return token

    def actions_used(self):
        return len(self.edges)

    def left(self, ceiling=100):
        return max(0, min(self.limit, ceiling) - len(self.edges))

    def history(self, node):
        return self._hist[node]

    def evidence(self):
        """Public ledger: parent/child tokens, action, observation, histories."""
        out = []
        for child in range(1, len(self.parents)):
            parent = self.parents[child]
            a = self.in_actions[child]
            out.append({"parent_node": parent, "child_node": child, "action": a,
                        "output": self.edges[child - 1][2],
                        "history_before": self._hist[parent],
                        "history_after": self._hist[child]})
        return out

    # -------- verifier-facing snapshot path helpers (public evidence only) ----
    def path_cost(self, start_node, suffix):
        """Number of new real actions needed to test suffix from this snapshot."""
        node = start_node; known = 0
        for a in suffix:
            nxt = self._child.get(node, {}).get(a)
            if nxt is None:
                break
            known += 1; node = nxt
        return len(suffix) - known

    def resolve_or_execute(self, start_node, suffix):
        """Reuse already-known path prefix (free ledger evidence); execute only
        missing transitions. Returns (outputs, new_actions, final_node)."""
        node = start_node; outputs = []; new = 0
        for a in suffix:
            nxt = self._child.get(node, {}).get(a)
            if nxt is not None:
                node = nxt; outputs.append(self.edges[node - 1][2]); continue
            tok, ok = self.try_step((node,), self._labels[a])
            if not ok:
                raise RuntimeError("action rejected")
            node = tok[0]; outputs.append(self.edges[node - 1][2]); new += 1
        return outputs, new, node
