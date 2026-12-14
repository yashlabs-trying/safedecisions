"""Generic interaction bridge for WorldCoder's world-model interface.

The bridge exposes only: initial observations, available actions, authorized probes
(step), action outcomes, reset, and the task objective. Ground-truth transition code,
evaluator seeds and future trajectories are kept behind the bridge.
"""
import copy
import inspect
import json
import sys
import time
from dataclasses import dataclass

from harness.common import UPSTREAM
if str(UPSTREAM) not in sys.path:
    sys.path.insert(0, str(UPSTREAM))

from worldcoder.envs.base import _State, _Action  # noqa: E402
from environments.suite36 import (  # noqa: E402
    FAMILY_WORLD, SCHEMA, KEY_TYPES, MISSION, make_actions, flatten,
    state_from_raw, WORLD_CLASS,
)


def generic_api(family, actions):
    types = KEY_TYPES[family]
    lines = [
        "# Interaction bridge state representation",
        "# state is a Python dict with these keys and JSON-compatible value types:",
    ]
    for k in SCHEMA[family]:
        lines.append(f"#   {k}: {types[k]}")
    lines.append("# action is one of the following strings (the available action labels):")
    lines.append("#   " + ", ".join(actions))
    lines.append("# transition(state, action) receives a state dict and an action string and returns a new state dict with all keys.")
    lines.append("# reward_func(state, action, next_state) returns (reward: float, done: bool).")
    lines.append("# Do not import modules or access files, environment variables, or the network.")
    return "\n".join(lines)


class GenericAction(_Action):
    def __init__(self, label, family=None):
        self.label = str(label)
        self.family = family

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
    def from_use_in_env(cls, use_in_env):
        return cls(use_in_env)

    def __eq__(self, other):
        return isinstance(other, GenericAction) and self.label == other.label

    def __hash__(self):
        return hash(("action", self.label))

    def __str__(self):
        return self.label

    def __repr__(self):
        return f"Action({self.label!r})"

    def pp(self):
        return self.label


class GenericState(_State):
    """Object-centric-free symbolic state backed by a JSON-compatible dict."""
    def __init__(self, data, family, actions, mission=None):
        self.data = {k: data[k] for k in SCHEMA[family]}
        self.family = family
        self.actions = tuple(actions)
        self.mission = mission or MISSION[family]

    def to_hashable(self):
        return json.dumps(self.data, sort_keys=True)

    def __hash__(self):
        return hash(self.to_hashable())

    def __eq__(self, other):
        return isinstance(other, GenericState) and self.data == other.data and self.family == other.family

    def to_pyrunnable(self, exec_globals=None):
        return copy.deepcopy(self.data)

    def check_valid_pyrunnable(self, pyrunnable):
        if not isinstance(pyrunnable, dict):
            return f"state must be a dict, got {type(pyrunnable).__name__}"
        keys = set(self.data.keys())
        if set(pyrunnable.keys()) != keys:
            return f"state keys mismatch: expected {sorted(keys)}, got {sorted(pyrunnable.keys())}"
        types = KEY_TYPES[self.family]
        for k, v in pyrunnable.items():
            t = types[k]
            if t == "bool":
                if not isinstance(v, bool):
                    return f"state[{k}] must be bool, got {type(v).__name__}"
            elif t == "int":
                if isinstance(v, bool) or not isinstance(v, int):
                    return f"state[{k}] must be int, got {type(v).__name__}"
        return None

    def from_pyrunnable(self, pyrunnable):
        return GenericState(pyrunnable, self.family, self.actions, self.mission)

    def __str__(self):
        return json.dumps(self.data, sort_keys=True)

    def __repr__(self):
        return self.__str__()

    def diff_in_texts(self, old_state):
        if not isinstance(old_state, GenericState):
            return "invalid old state"
        changes = []
        for k in SCHEMA[self.family]:
            a, b = old_state.data.get(k), self.data.get(k)
            if a != b:
                changes.append(f"{k}: {a} -> {b}")
        if not changes:
            return "Nothing happened."
        return "; ".join(changes)

    def get_valid_actions(self):
        return [GenericAction(a, self.family) for a in self.actions]

    def get_action_space(self):
        return self.get_valid_actions()

    def pp(self):
        return self.data


@dataclass
class Outcome:
    observation: dict
    reward: float
    done: bool
    accepted: bool
    log: str


class BridgeEnv:
    """Interaction bridge over one frozen REALITY-QUAL world instance."""
    def __init__(self, case, condition="black_box"):
        assert condition in ("black_box", "grey_box", "white_box")
        self.case = dict(case)
        self.family = case["family"]
        self.seed = int(case["seed"])
        self.id = case["id"]
        self.condition = condition
        self.world = FAMILY_WORLD[self.family]
        self.actions = make_actions(self.family)
        self.mission = MISSION[self.family]
        self.raw = self.world.initial()
        self.reset_count = 0
        self.step_count = 0
        self.logs = []
        self.rejected_logs = []
        self.reset()

    def reset(self, seed=None):
        if seed is not None:
            self.seed = int(seed)
        self.raw = self.world.initial()
        self.reset_count += 1
        self.step_count = 0
        return self.observation()

    def observation(self):
        return state_from_raw(self.family, self.raw)

    def objective(self):
        return self.mission

    def state_obj(self):
        return GenericState(self.observation(), self.family, self.actions, self.mission)

    def step(self, action):
        label = action.label if isinstance(action, GenericAction) else str(action)
        if label not in self.actions:
            self.step_count += 1
            msg = f"invalid action: {label}"
            self.logs.append({"t": self.step_count, "action": label, "accepted": False, "log": msg})
            self.rejected_logs.append(msg)
            return Outcome(copy.deepcopy(self.observation()), float(self.world.reward(self.raw)),
                           bool(self.world.terminated(self.raw)), False, msg)
        try:
            new_raw = self.world.step(copy.deepcopy(self.raw), label)
            accepted, msg = True, ""
            self.raw = list(new_raw)
        except Exception as e:
            accepted, msg = False, str(e)
            self.rejected_logs.append(msg)
        self.step_count += 1
        obs = self.observation()
        reward = float(self.world.reward(self.raw))
        done = bool(self.world.terminated(self.raw))
        rec = {"t": self.step_count, "action": label, "accepted": accepted, "log": msg,
               "state": obs, "reward": reward, "done": done}
        self.logs.append(rec)
        return Outcome(obs, reward, done, accepted, msg)

    def probe(self, action):
        return self.step(action)

    def metadata(self, condition=None):
        condition = condition or self.condition
        api = generic_api(self.family, self.actions)
        meta = {
            "name": self.family,
            "condition": condition,
            "api": api,
            "state_keys": SCHEMA[self.family],
            "value_types": KEY_TYPES[self.family],
            "actions": list(self.actions),
            "objective": self.mission,
            "contains_hidden_rules": False,
        }
        if condition in ("grey_box", "white_box"):
            meta["logs"] = list(self.logs)
            meta["rejection_logs"] = list(self.rejected_logs)
            meta["structural_metadata"] = {
                "state_fields": SCHEMA[self.family],
                "field_types": KEY_TYPES[self.family],
                "action_labels": list(self.actions),
                "observations_seen": self.step_count,
                "resets": self.reset_count,
            }
        if condition == "white_box":
            cls = WORLD_CLASS[self.family]
            meta["authorized_source"] = inspect.getsource(cls)
        return meta

    def llm_metadata(self, condition=None):
        """Render bridge metadata into the text passed to WorldCoder's env_metadata['api']."""
        meta = self.metadata(condition)
        parts = [meta["api"], "\n# Task objective: " + meta["objective"]]
        if condition in ("grey_box", "white_box"):
            parts.append("\n# Authorized grey-box structural metadata: " + json.dumps(
                meta["structural_metadata"], sort_keys=True))
            if meta.get("rejection_logs"):
                parts.append("\n# Observed execution logs (action rejected): " +
                             json.dumps(meta["rejection_logs"][-20:], sort_keys=True))
            else:
                parts.append("\n# Observed execution logs: no rejected actions observed")
        if condition == "white_box":
            parts.append("\n# Authorized source inspection (ground-truth environment implementation):\n" +
                         meta["authorized_source"])
        return "\n".join(parts)


def collect_experiences(env, n, policy="random", seed=0, start_obs=True):
    """Collect (state, mission, action, next_state, reward, done) via a policy."""
    import random
    rng = random.Random(seed)
    env.reset(seed=env.seed)
    obs = env.observation()
    exps = []
    trace = []
    actions = list(env.actions)
    cursor = 0
    for i in range(n):
        if policy == "random":
            a = rng.choice(actions)
        elif policy == "sequential":
            a = actions[cursor % len(actions)]
            cursor += 1
        elif policy == "random_valid":
            # random but prefer accepted transitions once known from trace
            a = rng.choice(actions)
        else:
            raise ValueError(policy)
        out = env.step(a)
        state = GenericState(obs, env.family, env.actions, env.mission)
        next_state = GenericState(out.observation, env.family, env.actions, env.mission)
        exps.append({
            "state": state, "mission": env.mission, "action": GenericAction(a, env.family),
            "state_next": next_state, "reward": out.reward, "done": out.done,
            "accepted": out.accepted, "log": out.log,
        })
        trace.append({"step": i + 1, "action": a, "accepted": out.accepted, "log": out.log,
                      "state": obs, "next_state": out.observation,
                      "reward": out.reward, "done": out.done})
        obs = out.observation
    return exps, trace


def experience_dict(exps):
    d = {}
    for e in exps:
        key = (e["state"], e["mission"], e["action"], e["state_next"], e["reward"], e["done"])
        d[key] = {k: e[k] for k in ("state", "mission", "action", "state_next", "reward", "done")}
    return d
