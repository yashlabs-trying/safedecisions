"""Causal micro-worlds for Test C (16 worlds: 8 mechanism categories x 2 variants).

Observations expose only visible fields; hidden variables stay inside the environment.
Schemas/actions are registered dynamically in environments.suite36 so WorldCoder's
GenericState and the sandbox can execute generated programs on these worlds.
"""
import copy
import json
import random

import environments.suite36 as s36
from harness.bridge import GenericAction, GenericState, generic_api

CATEGORIES = [
    "conditional_effect", "hidden_precondition", "delayed_consequence",
    "counter_threshold", "interacting_sequence", "hidden_common_cause",
    "identical_observations_hidden_state", "unseen_mechanism_combination",
]


class CausalWorld:
    def __init__(self, wid, category, variant, seed):
        self.family = wid
        self.id = wid
        self.category = category
        self.variant = variant
        self.seed = seed
        self.rng = random.Random(seed)
        self._build()

    def _register(self):
        s36.SCHEMA[self.family] = self.schema
        s36.KEY_TYPES[self.family] = self.types
        s36.MISSION[self.family] = self.mission

    def _build(self):
        cat, v = self.category, self.variant
        if cat == "conditional_effect":
            self.schema = ["x", "gate"]
            self.types = {"x": "int", "gate": "int"}
            self.actions = ["set_gate0", "set_gate1", "toggle_x"]
            self.initial = {"x": 0, "gate": v}
            self.mission = "maximize active output"
            self._step = self._step_conditional
        elif cat == "hidden_precondition":
            self.schema = ["x"]
            self.types = {"x": "int"}
            self.actions = ["pickup", "toggle", "drop"]
            self.initial = {"x": 0}
            self._hidden0 = {"key": v}
            self.mission = "maximize active output"
            self._step = self._step_hidden_precondition
        elif cat == "delayed_consequence":
            self.schema = ["x", "presses", "ticks"]
            self.types = {"x": "int", "presses": "int", "ticks": "int"}
            self.actions = ["press", "tick"]
            self.initial = {"x": 0, "presses": 0, "ticks": 0}
            self._hidden0 = {"pending": 0}
            self.delay = 2 + v
            self.mission = "activate the delayed output"
            self._step = self._step_delayed
        elif cat == "counter_threshold":
            self.schema = ["n", "alarm"]
            self.types = {"n": "int", "alarm": "int"}
            self.actions = ["inc", "reset"]
            self.initial = {"n": 0, "alarm": 0}
            self.threshold = 3 + 2 * v
            self.mission = "trigger the alarm"
            self._step = self._step_threshold
        elif cat == "interacting_sequence":
            self.schema = ["x", "last"]
            self.types = {"x": "int", "last": "int"}
            self.actions = ["a", "b", "reset"]
            self.initial = {"x": 0, "last": -1}
            self.mission = "reach the target output"
            self._step = self._step_interacting
        elif cat == "hidden_common_cause":
            self.schema = ["a", "b"]
            self.types = {"a": "int", "b": "int"}
            self.actions = ["cause_on", "cause_off", "set_a0", "set_a1", "set_b0", "set_b1"]
            self.initial = {"a": v, "b": v}
            self._hidden0 = {"z": v}
            self.mission = "maximize both outputs"
            self._step = self._step_common_cause
        elif cat == "identical_observations_hidden_state":
            self.schema = ["x"]
            self.types = {"x": "int"}
            self.actions = ["act", "flip_secret"]
            self.initial = {"x": 0}
            self._hidden0 = {"mode": v}
            self.mission = "maximize active output"
            self._step = self._step_identical_obs
        else:  # unseen_mechanism_combination
            self.schema = ["x", "n", "alarm"]
            self.types = {"x": "int", "n": "int", "alarm": "int"}
            self.actions = ["set_gate1", "set_gate0", "press", "tick", "inc", "reset_n"]
            self.initial = {"x": 0, "n": 0, "alarm": 0}
            self._hidden0 = {"gate": v, "pending": 0}
            self.threshold = 3 + v
            self.delay = 2 + v
            self.mission = "trigger alarm and activate output"
            self._step = self._step_combination
        self._register()

    def reset(self, seed=None):
        self.state = copy.deepcopy(self.initial)
        self.hidden = copy.deepcopy(getattr(self, "_hidden0", {}))
        return self.observation()

    def observation(self):
        return {k: int(self.state[k]) for k in self.schema}

    def state_obj(self):
        return GenericState(self.observation(), self.family, self.actions, self.mission)

    def _reward(self, obs):
        if self.category == "conditional_effect":
            return float(obs["x"])
        if self.category == "hidden_precondition":
            return float(obs["x"])
        if self.category == "delayed_consequence":
            return float(obs["x"])
        if self.category == "counter_threshold":
            return float(obs["alarm"])
        if self.category == "interacting_sequence":
            return float(obs["x"])
        if self.category == "hidden_common_cause":
            return float(obs["a"] + obs["b"])
        if self.category == "identical_observations_hidden_state":
            return float(obs["x"])
        return float(obs["alarm"] + obs["x"])

    def _step_conditional(self, s, a):
        if a == "set_gate0":
            s["gate"] = 0
        elif a == "set_gate1":
            s["gate"] = 1
        elif a == "toggle_x" and s["gate"] == 1:
            s["x"] = 1 - s["x"]

    def _step_hidden_precondition(self, s, a):
        if a == "pickup":
            self.hidden["key"] = 1
        elif a == "drop":
            self.hidden["key"] = 0
        elif a == "toggle" and self.hidden.get("key", 0) == 1:
            s["x"] = 1 - s["x"]

    def _step_delayed(self, s, a):
        if a == "press":
            s["presses"] += 1
            self.hidden["pending"] = self.delay
        elif a == "tick":
            s["ticks"] += 1
            if self.hidden.get("pending", 0) > 0:
                self.hidden["pending"] -= 1
                if self.hidden["pending"] == 0:
                    s["x"] = 1 - s["x"]

    def _step_threshold(self, s, a):
        if a == "inc":
            s["n"] += 1
        elif a == "reset":
            s["n"] = 0
        s["alarm"] = 1 if s["n"] >= self.threshold else 0

    def _step_interacting(self, s, a):
        if a == "reset":
            s["x"] = 0; s["last"] = -1
        elif a == "a":
            if s["last"] == 1:
                s["x"] = 1
            s["last"] = 0
        elif a == "b":
            if s["last"] == 0:
                s["x"] = 0
            s["last"] = 1

    def _step_common_cause(self, s, a):
        if a == "cause_on":
            self.hidden["z"] = 1
            s["a"] = 1; s["b"] = 1
        elif a == "cause_off":
            self.hidden["z"] = 0
            s["a"] = 0; s["b"] = 0
        elif a == "set_a0":
            s["a"] = 0
        elif a == "set_a1":
            s["a"] = 1
        elif a == "set_b0":
            s["b"] = 0
        elif a == "set_b1":
            s["b"] = 1

    def _step_identical_obs(self, s, a):
        if a == "flip_secret":
            self.hidden["mode"] = 1 - self.hidden.get("mode", 0)
        elif a == "act":
            s["x"] = 1 if self.hidden.get("mode", 0) == 0 else 0

    def _step_combination(self, s, a):
        if a == "set_gate1":
            self.hidden["gate"] = 1
        elif a == "set_gate0":
            self.hidden["gate"] = 0
        elif a == "press":
            if self.hidden.get("gate", 0) == 1:
                self.hidden["pending"] = self.delay
        elif a == "tick":
            if self.hidden.get("pending", 0) > 0:
                self.hidden["pending"] -= 1
                if self.hidden["pending"] == 0:
                    s["x"] = 1 - s["x"]
        elif a == "inc":
            s["n"] += 1
        elif a == "reset_n":
            s["n"] = 0
        s["alarm"] = 1 if (s["n"] >= self.threshold and s["x"] == 1) else 0

    def step(self, action):
        label = action.label if isinstance(action, GenericAction) else str(action)
        if label not in self.actions:
            return self.observation(), self._reward(self.observation()), False, False
        snap = (dict(self.state), dict(self.hidden))
        self._step(self.state, label)
        changed = (self.state != snap[0]) or (self.hidden != snap[1])
        reward = self._reward(self.state)
        return self.observation(), reward, False, True

    def metadata(self, condition="black_box"):
        return {"name": self.family, "condition": condition, "api": generic_api(self.family, self.actions),
                "state_keys": self.schema, "value_types": self.types, "actions": list(self.actions),
                "objective": self.mission, "contains_hidden_rules": False}

    def llm_metadata(self, condition="black_box"):
        return generic_api(self.family, self.actions) + "\n# Task objective: " + self.mission


def make_causal_worlds():
    worlds = []
    for ci, cat in enumerate(CATEGORIES):
        for v in range(2):
            wid = f"causal_{ci}_{v}"
            worlds.append(CausalWorld(wid, cat, v, 20261214 + ci * 10 + v))
    return worlds


def flow(env, actions):
    """Reset env and execute action labels; return truth query rows."""
    env.reset()
    obs = env.observation()
    rows = []
    for a in actions:
        out = env.step(a)
        rows.append({"state": obs, "action": a, "next_state": out[0], "reward": out[1], "done": out[2]})
        obs = out[0]
    return rows


def counterfactual_actions(env, n=40, seed=0):
    rng = random.Random(seed)
    rows = []
    # systematic intervention probes plus random sequences outside training history
    probes = [[a] for a in env.actions]
    probes += [[a, b] for a in env.actions for b in env.actions]
    rng.shuffle(probes)
    for seq in probes[:max(1, n // 2)]:
        env.reset()
        obs = env.observation()
        for a in seq:
            out = env.step(a)
            rows.append({"state": obs, "action": a, "next_state": out[0], "reward": out[1], "done": out[2],
                         "context": seq[:seq.index(a) + 1]})
            obs = out[0]
    while len(rows) < n:
        env.reset()
        obs = env.observation()
        for a in [rng.choice(env.actions) for _ in range(4)]:
            out = env.step(a)
            rows.append({"state": obs, "action": a, "next_state": out[0], "reward": out[1], "done": out[2],
                         "context": [a]})
            obs = out[0]
            if len(rows) >= n:
                break
    return rows[:n]
