"""Standalone worker executed inside the disposable sandbox subprocess.

It receives only bridge schema/action metadata and generated model code; it does not
import the evaluation harness or any frozen ground-truth world module.
"""
import copy
import json
import sys
import time

payload = json.loads(sys.stdin.read())
UPSTREAM = payload["upstream"]
if UPSTREAM not in sys.path:
    sys.path.insert(0, UPSTREAM)

import nltk  # noqa: E402
nltk.download = lambda *a, **k: True
from worldcoder.envs.base import _State, _Action  # noqa: E402
from worldcoder.agent.world_model import WorldModel  # noqa: E402

SCHEMA = payload["schema"]
KEY_TYPES = payload["key_types"]
ACTIONS = payload["actions"]
FAMILY = payload["family"]
MISSION = payload["mission"]


class Action(_Action):
    def __init__(self, label):
        self.label = str(label)
    def to_hashable(self):
        return ("action", self.label)
    def to_pyrunnable(self, exec_globals=None):
        return self.label
    @classmethod
    def check_valid_pyrunnable(cls, pyrunnable):
        return isinstance(pyrunnable, str)
    @classmethod
    def from_pyrunnable(cls, pyrunnable):
        return cls(pyrunnable)
    def to_use_in_env(self):
        return self.label
    @classmethod
    def from_use_in_env(cls, x):
        return cls(x)
    def __eq__(self, other):
        return isinstance(other, Action) and self.label == other.label
    def __hash__(self):
        return hash(("action", self.label))
    def __str__(self):
        return self.label
    def __repr__(self):
        return f"Action({self.label!r})"
    def pp(self):
        return self.label


class State(_State):
    def __init__(self, data):
        self.data = dict(data)
    def to_hashable(self):
        return json.dumps(self.data, sort_keys=True)
    def __hash__(self):
        return hash(self.to_hashable())
    def __eq__(self, other):
        return isinstance(other, State) and self.data == other.data
    def to_pyrunnable(self, exec_globals=None):
        return copy.deepcopy(self.data)
    def check_valid_pyrunnable(self, pyrunnable):
        if not isinstance(pyrunnable, dict):
            return "state must be a dict"
        if set(pyrunnable.keys()) != set(SCHEMA):
            return "state keys mismatch: expected " + str(sorted(SCHEMA)) + ", got " + str(sorted(pyrunnable.keys()))
        for k, v in pyrunnable.items():
            if k not in KEY_TYPES:
                return f"unknown state key: {k}"
            t = KEY_TYPES[k]
            if t == "bool" and not isinstance(v, bool):
                return f"{k} must be bool"
            if t == "int" and (isinstance(v, bool) or not isinstance(v, int)):
                return f"{k} must be int"
        return None
    def from_pyrunnable(self, pyrunnable):
        return State(pyrunnable)
    def __str__(self):
        return json.dumps(self.data, sort_keys=True)
    def __repr__(self):
        return self.__str__()
    def diff_in_texts(self, old_state):
        changes = []
        for k in SCHEMA:
            a, b = old_state.data.get(k), self.data.get(k)
            if a != b:
                changes.append(f"{k}: {a} -> {b}")
        return "; ".join(changes) if changes else "Nothing happened."
    def get_valid_actions(self):
        return [Action(a) for a in ACTIONS]
    def get_action_space(self):
        return self.get_valid_actions()
    def pp(self):
        return self.data


def main():
    op = payload["op"]
    t0 = time.perf_counter()
    try:
        wm = WorldModel(payload["transit_code"], {str(MISSION): payload["reward_code"]})
    except Exception as e:
        print(json.dumps({"ok": False, "error": f"WorldModel init failed: {type(e).__name__}: {e}"}))
        return
    if op == "predict":
        out = []
        for state, action in payload["queries"]:
            try:
                st = State(state)
                pred = wm.predict([(st, MISSION, Action(action))])[0]
                if isinstance(pred, Exception):
                    out.append({"ok": False, "error": str(pred)})
                else:
                    ns, r, d = pred
                    out.append({"ok": True, "state": ns.data, "reward": float(r), "done": bool(d)})
            except Exception as e:
                out.append({"ok": False, "error": f"{type(e).__name__}: {e}"})
        print(json.dumps({"ok": True, "predictions": out, "elapsed_sec": time.perf_counter() - t0}))
    elif op == "rollout":
        state = State(payload["initial_state"])
        rows = []
        for i, a in enumerate(payload["actions"]):
            try:
                pred = wm.predict([(state, MISSION, Action(a))])[0]
                if isinstance(pred, Exception):
                    rows.append({"step": i + 1, "action": a, "ok": False, "error": str(pred)})
                    break
                ns, r, d = pred
                rows.append({"step": i + 1, "action": a, "ok": True, "state": ns.data,
                             "reward": float(r), "done": bool(d)})
                state = ns
            except Exception as e:
                rows.append({"step": i + 1, "action": a, "ok": False, "error": f"{type(e).__name__}: {e}"})
                break
        print(json.dumps({"ok": True, "rows": rows, "elapsed_sec": time.perf_counter() - t0}))
    else:
        print(json.dumps({"ok": False, "error": f"unknown op {op}"}))


if __name__ == "__main__":
    main()
