"""Frozen REALITY-QUAL 120-environment suite and Phase 17 disposable fixtures.

The six frozen world families are an exact, hash-attributed copy of the independent
REALITY-QUAL executable worlds (MIT, SafeDecisions repository). Phase 17 imports them
as black-box interaction environments; their hand-written Graph IR is never given to
the automatic constructor. Additional disposable worlds are defined here for adapter
falsification, competing-hypothesis, drift, transfer and RL experiments.
"""

from __future__ import annotations

import copy
import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import frozen_worlds as fw
from .interaction import GenericEnvironment, InMemoryWorld

HERE = Path(__file__).resolve().parent
SUITE_MANIFEST = HERE / "frozen_environment_suite.json"
FAMILY_BY_WORLD = {w.family: w for w in fw.WORLDS}
DEV_SEALED = ["filesystem", "git_repository", "sqlite_database", "software_python"]
HELD_OUT = ["infrastructure", "distributed_workflow"]


def load_manifest() -> List[Dict[str, Any]]:
    data = json.loads(SUITE_MANIFEST.read_text())
    return data["cases"]


def make_schedule(world, n, seed):
    return fw.make_schedule(world, n, seed)


def partial_schedule(world, horizon, seed):
    return fw.partial_schedule(world, horizon, seed)


def replay(world, schedule, allow_reject=True):
    return fw.replay(world, schedule, allow_reject)


def check_world(world, row, got):
    return fw.check_world(world, row, got)


class PerturbedFrozenWorld(GenericEnvironment):
    """Wrap a frozen world with an optional hidden behavioral perturbation.

    Used for drift, mirror and transfer experiments. The wrapper never exposes the
    perturbation to the learner; only actions and observations are visible.
    """

    def __init__(self, base_world, perturbation=None, seed=0):
        self.base = base_world
        self.family = getattr(base_world, "family", "base")
        self.perturbation = perturbation or {}
        self.rng = random.Random(seed)
        self.seed = seed
        self._labels = list(base_world.labels())
        self._labels_map = {l: l for l in self._labels}
        self._pre_lookup = {}
        # Precompute initial visible state for perturbations that need a hidden step count.
        self.initial_state = tuple(base_world.initial())
        self._step_count = 0

    def initial(self):
        self._step_count = 0
        return self.initial_state

    def labels(self):
        return list(self._labels)

    def _visible(self, state):
        p = self.perturbation
        if p.get("kind") == "hidden_slot":
            drop = p.get("drop_index")
            return tuple(x for i, x in enumerate(state) if i != drop)
        return tuple(state)

    def _map_action(self, label):
        p = self.perturbation
        if p.get("kind") == "rename":
            mapping = p.get("map", {})
            return mapping.get(label, label)
        if p.get("kind") == "polarity_triggered" and self._step_count >= p.get("after", 0):
            # A selected action has an inverted actuator effect only after the trigger step.
            target = p.get("action")
            if label == target:
                # The base world has no polarity concept; emulate by mapping to an
                # alternate action where provided, otherwise mark rejected/reversed.
                return p.get("alt", label)
        return label

    def _unmap_state(self, label, before, after):
        p = self.perturbation
        if p.get("kind") == "rename":
            inv = {v: k for k, v in p.get("map", {}).items()}
            # only action names are renamed; state is unchanged
        return after

    def _apply_effect_override(self, label, before, after, accepted):
        p = self.perturbation
        if not accepted:
            return after
        kind = p.get("kind")
        if kind == "constant_offset":
            idx = p.get("index")
            delta = p.get("delta", 0)
            if 0 <= idx < len(after):
                vals = list(after)
                vals[idx] = vals[idx] + delta
                return tuple(vals)
        if kind == "conditional_effect":
            idx = p.get("index")
            cond_idx = p.get("cond_index")
            cond_val = p.get("cond_value")
            delta = p.get("delta", 0)
            if 0 <= idx < len(after) and 0 <= cond_idx < len(after) and before[cond_idx] == cond_val:
                vals = list(after)
                vals[idx] = vals[idx] + delta
                return tuple(vals)
        if kind == "threshold_block":
            idx = p.get("index")
            threshold = p.get("threshold")
            action = p.get("action")
            if label == action and 0 <= idx < len(before) and before[idx] >= threshold:
                return before
        if kind == "drop_action":
            if label == p.get("action"):
                return before
        return after

    def try_step(self, state, label):
        full_state = tuple(state)
        mapped = self._map_action(label)
        if mapped not in self._labels_map:
            return full_state, False
        # Run base transition, then apply a visible perturbation.
        try:
            ns, ok = self.base.try_step(list(full_state), mapped)
        except Exception:
            return full_state, False
        if not ok or ns is None:
            return full_state, False
        self._step_count += 1
        ns = tuple(ns)
        ns = self._apply_effect_override(label, full_state, ns, True)
        if self.perturbation.get("kind") == "hidden_slot":
            return self._visible(ns), True
        return ns, True

    def reward(self, state):
        return self.base.reward(list(state))

    def terminated(self, state):
        return bool(self.base.terminated(list(state)))

    def invariants(self, state):
        return tuple(bool(x) for x in self.base.invariants(list(state)))


# ---------------------------------------------------------------- synthetic fixtures
class ActivationWorld(GenericEnvironment):
    """A tiny unfamiliar activation world with pluggable causal mechanism."""

    def __init__(
        self,
        mechanism: str = "always",
        n: int = 3,
        polarity: int = 0,
        threshold: int = 4,
        delay: int = 2,
        dependency: Optional[int] = None,
        resource_limit: int = 5,
        seed: int = 0,
        changed_mechanism: Optional[str] = None,
        change_after: Optional[int] = None,
    ):
        self.mechanism = mechanism
        self.n = n
        self.polarity = polarity
        self.threshold = threshold
        self.delay = delay
        self.dependency = 0 if (dependency is None and mechanism == "needs_dependency") else dependency
        self.resource_limit = resource_limit
        self.seed = seed
        self.changed_mechanism = changed_mechanism
        self.change_after = change_after
        self._steps = 0
        self.family = f"activation_{mechanism}"

    def initial(self):
        # State: [active, resource, latent_timer, latent_mode, dep_active]
        return (0, 0, 0, 0, 0)

    def labels(self):
        return [
            "activate",
            "deactivate",
            "add_resource",
            "consume_resource",
            "enable_dependency",
            "disable_dependency",
            "sleep",
        ]

    def _mech(self):
        if self.change_after is not None and self._steps >= self.change_after and self.changed_mechanism:
            return self.changed_mechanism
        return self.mechanism

    def try_step(self, state, label):
        active, resource, timer, mode, dep = state
        m = self._mech()
        if label == "activate":
            if m == "always":
                active = 1
            elif m == "toggle":
                active = 1 - active
            elif m == "needs_resource":
                if resource <= 0:
                    return state, False
                active = 1
                resource -= 1
            elif m == "needs_dependency":
                needed = self.dependency if self.dependency is not None else 0
                if not dep:
                    return state, False
                active = 1
            elif m == "delayed":
                if timer <= 0:
                    timer = self.delay
                    active = 0
                else:
                    active = 1
            elif m == "threshold":
                active = 1 if resource + (1 if dep else 0) >= self.threshold else 0
            elif m == "conditional":
                active = 1 if dep else 0
            else:
                return state, False
            if m not in ("delayed",):
                timer = 0
            mode = 1 if active else 0
        elif label == "deactivate":
            active = 0
            timer = 0
            mode = 0
        elif label == "add_resource":
            resource = min(self.resource_limit, resource + 1)
        elif label == "consume_resource":
            if resource <= 0:
                return state, False
            resource -= 1
        elif label == "enable_dependency":
            dep = 1
        elif label == "disable_dependency":
            dep = 0
        elif label == "sleep":
            pass
        else:
            return state, False
        if m == "delayed" and timer > 0 and label != "activate":
            # Timer only advances on activate in this simple mechanism.
            pass
        self._steps += 1
        return (active, resource, timer, mode, dep), True

    def reward(self, state):
        return 1.0 if state[0] else 0.0

    def terminated(self, state):
        return False

    def invariants(self, state):
        return (state[1] >= 0,)


class ParametricRuleWorld(GenericEnvironment):
    """Synthetic compact-rule benchmark with parameterized counters and capabilities."""

    def __init__(self, n_bits: int = 2, alphabet: int = 2, dependency_depth: int = 2, hidden_states: int = 0, seed: int = 0):
        self.n_bits = n_bits
        self.alphabet = alphabet
        self.dependency_depth = dependency_depth
        self.hidden_states = hidden_states
        self.seed = seed
        self.family = "synthetic_parametric"

    def initial(self):
        return tuple([0] * self.n_bits + [0] * (1 + self.dependency_depth) + [0] * (self.hidden_states > 0))

    def labels(self):
        labs = []
        for i in range(self.n_bits):
            labs.append(f"inc_{i}")
            labs.append(f"dec_{i}")
            labs.append(f"set_{i}")
        for k in range(2, self.alphabet + 1):
            labs.append(f"advance_{k}")
        labs.append("tick")
        return labs

    def try_step(self, state, label):
        vals = list(state)
        if label.startswith("inc_"):
            i = int(label.split("_")[1])
            vals[i] = min(3, vals[i] + 1)
        elif label.startswith("dec_"):
            i = int(label.split("_")[1])
            vals[i] = max(0, vals[i] - 1)
        elif label.startswith("set_"):
            i = int(label.split("_")[1])
            vals[i] = 0 if vals[i] else 1
        elif label.startswith("advance_"):
            k = int(label.split("_")[1])
            vals[-1] = (vals[-1] + k) % 5
        elif label == "tick":
            for j in range(self.n_bits, self.n_bits + self.dependency_depth + 1):
                vals[j] = 1 if (j == self.n_bits or vals[j - 1]) else 0
        else:
            return tuple(vals), False
        return tuple(vals), True

    def reward(self, state):
        return float(sum(state[: self.n_bits]))

    def terminated(self, state):
        return False

    def invariants(self, state):
        return (all(x >= 0 for x in state),)


class PolarityWorld(GenericEnvironment):
    """Visible progress; actuator polarity flips after a version-dependent threshold.

    A model learned while flip_after is unreachable is a valid adapter for that
    version and becomes stale when the environment version changes. The trigger is
    an ordinary observable progress change, so drift is detectable after it occurs.
    """

    def __init__(self, flip_after: int = 10**9, seed: int = 0):
        self.flip_after = flip_after
        self.seed = seed
        self.family = "polarity_fixture"

    def initial(self):
        return (0, 0)

    def labels(self):
        return ["advance", "set_on", "set_off"]

    def try_step(self, state, label):
        on, progress = state
        flipped = progress >= self.flip_after
        if label == "advance":
            return (on, progress + 1), True
        if label == "set_on":
            return (0 if flipped else 1, progress), True
        if label == "set_off":
            return (1 if flipped else 0, progress), True
        return tuple(state), False

    def reward(self, state):
        return float(state[0])

    def terminated(self, state):
        return False

    def invariants(self, state):
        return (state[1] >= 0,)


class RareDelayWorld(GenericEnvironment):
    """Completion occurs only after a rare repeated-action boundary (4 triggers)."""

    def __init__(self, required: int = 4, seed: int = 0):
        self.required = required
        self.seed = seed
        self.family = "rare_delay_fixture"

    def initial(self):
        return (0, 0)

    def labels(self):
        return ["trigger", "reset_count"]

    def try_step(self, state, label):
        done, count = state
        if label == "trigger":
            count += 1
            # Immediate completion matches the assumed adapter for ordinary counts;
            # only the rare boundary count diverges (a delayed/rare defect).
            done = 0 if count == self.required else 1
            return (done, count), True
        if label == "reset_count":
            return (done, 0), True
        return tuple(state), False

    def reward(self, state):
        return float(state[0])

    def terminated(self, state):
        return False

    def invariants(self, state):
        return (state[1] >= 0,)


class StringObservationWorld(GenericEnvironment):
    """An environment outside the supported typed observation representation."""

    def __init__(self):
        self.family = "unsupported_string_state"

    def initial(self):
        return ("off", 0)

    def labels(self):
        return ["on", "off", "bump"]

    def try_step(self, state, label):
        mode, n = state
        if label == "on":
            return ("on", n), True
        if label == "off":
            return ("off", n), True
        if label == "bump":
            return (mode, n + 1), True
        return tuple(state), False

    def reward(self, state):
        return 1.0 if state[0] == "on" else 0.0

    def terminated(self, state):
        return False

    def invariants(self, state):
        return (state[1] >= 0,)


class NondeterministicWorld(GenericEnvironment):
    """Unsupported stochastic transition family: same observation/action has two outcomes."""

    def __init__(self, seed: int = 0):
        self.seed = seed
        self._n = 0
        self.family = "unsupported_nondeterministic"

    def initial(self):
        return (0, 0)

    def labels(self):
        return ["flip"]

    def try_step(self, state, label):
        a, b = state
        if label != "flip":
            return tuple(state), False
        self._n += 1
        # Deterministic alternation only depends on internal hidden step parity.
        return ((a ^ 1), b), True

    def reward(self, state):
        return float(state[0])

    def terminated(self, state):
        return False

    def invariants(self, state):
        return (True,)


class HiddenStateWorld(GenericEnvironment):
    """A hidden local state machine affects observed transitions."""

    def __init__(self, seed: int = 0):
        self.seed = seed
        self.family = "unsupported_hidden_state"

    def initial(self):
        return (0,)

    def labels(self):
        return ["pulse"]

    def try_step(self, state, label):
        # Internal counter not exposed in observation; deterministic parity cycle.
        import hashlib
        # Derive hidden state from call count stored in a module-like attribute.
        self._k = getattr(self, "_k", 0) + 1
        if label != "pulse":
            return tuple(state), False
        return ((self._k % 3 == 0) ^ bool(state[0]),), True

    def reward(self, state):
        return float(state[0])

    def terminated(self, state):
        return False

    def invariants(self, state):
        return (True,)


def frozen_env_for_case(case: Dict[str, Any], mode: str = "black-box") -> InMemoryWorld:
    w = FAMILY_BY_WORLD[case["family"]]
    return InMemoryWorld(w, family=case["family"], seed=case.get("seed"))
