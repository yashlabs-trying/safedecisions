"""Frozen candidate wrappers and verifier-facing prediction interfaces."""
from __future__ import annotations
import hashlib, json
from phase28.bench.oracle import decode

def freeze(x):
    if isinstance(x, (list, tuple)):
        return tuple(freeze(v) for v in x)
    if isinstance(x, dict):
        return tuple(sorted((k, freeze(v)) for k, v in x.items()))
    return x

class FrozenCandidate:
    """Versioned frozen PredictionModel exposed as predict(history, actions)."""
    def __init__(self, model, labels, name="top_candidate"):
        self.model = model; self.labels = tuple(labels); self.name = name
        try:
            payload = json.dumps(model.descriptor, sort_keys=True, default=str)
        except Exception:
            payload = repr(model.descriptor)
        self.version = hashlib.sha256(payload.encode()).hexdigest()[:16]
        self.initial_state = tuple(model.initial)
        self._states = {(): self.initial_state}
        self._alt = None

    def state_after(self, history):
        history = tuple(history)
        if history in self._states:
            return self._states[history]
        prev = self.state_after(history[:-1])
        if prev is None:
            self._states[history] = None; return None
        try:
            out = self.model.step(prev, self.labels[history[-1]])
            if out.error or not out.accepted:
                state = None
            else:
                state = tuple(out.state)
        except Exception:
            state = None
        self._states[history] = state
        return state

    def trace(self, history, suffix):
        state = self.state_after(tuple(history))
        if state is None:
            return None
        outputs = []
        for a in suffix:
            try:
                out = self.model.step(state, self.labels[a])
                if out.error or not out.accepted:
                    return None
                state = tuple(out.state); outputs.append(state[0])
            except Exception:
                return None
        return tuple(outputs)

    def rollout(self, tape_actions):
        state = self.initial_state; outputs = []
        for a in tape_actions:
            try:
                out = self.model.step(state, self.labels[a])
                if out.error or not out.accepted:
                    break
                state = tuple(out.state); outputs.append(state[0])
            except Exception:
                break
        return outputs

    def rollout_scoped(self, tape_actions, approvals, scope):
        """Open-loop prediction gated by exact-history or generalized approval."""
        state = self.initial_state; history = (); outputs = []
        for a in tape_actions:
            key = (history, a) if scope == "exact" else (freeze(state), a)
            if key not in approvals:
                break
            try:
                out = self.model.step(state, self.labels[a])
                if out.error or not out.accepted:
                    break
                state = tuple(out.state); outputs.append(state[0])
                history = history + (a,)
            except Exception:
                break
        return outputs

class DescriptorCandidate:
    """Executable learner-returned alternative descriptor (not ground truth)."""
    def __init__(self, descriptor, labels, initial_obs, name="alt"):
        self.descriptor = descriptor; self.labels = tuple(labels); self.initial_obs = initial_obs; self.name = name
        memory, step = decode(descriptor, initial_obs)
        self.initial_memory = memory; self.stepfn = step
        self._mem = {(): memory}

    def state_after_mem(self, history):
        history = tuple(history)
        if history in self._mem:
            return self._mem[history]
        prev = self.state_after_mem(history[:-1])
        if prev is None:
            self._mem[history] = None; return None
        try:
            nxt, out = self.stepfn(prev, history[-1])
        except Exception:
            nxt = None
        self._mem[history] = nxt
        return nxt

    def trace(self, history, suffix):
        mem = self.state_after_mem(tuple(history))
        if mem is None: return None
        outputs = []
        for a in suffix:
            try:
                mem, out = self.stepfn(mem, a)
                if not isinstance(out, int) or not (0 <= out < 2**53):
                    return None
                outputs.append(out)
            except Exception:
                return None
        return tuple(outputs)
