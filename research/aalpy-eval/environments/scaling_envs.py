"""Scaling environments for Test J (bounded state-space stress)."""
from __future__ import annotations

from harness.core import GenericEnvironment


class BinarySwitchesEnv(GenericEnvironment):
    def __init__(self, n_vars):
        self.n_vars = n_vars
        super().__init__(f"j_switches_{n_vars}", "scaling_switches", seed=1,
                         tags=("independent_state_variables", "state_explosion"),
                         parameters={"n_vars": n_vars})

    def state_space_size(self):
        return 2 ** self.n_vars

    def _define_actions(self):
        return [f"toggle_{i}" for i in range(self.n_vars)]

    def _reset_impl(self):
        self.bits = [0] * self.n_vars
        return {"bits": list(self.bits)}

    def _step_impl(self, a):
        i = int(a.split("_")[1])
        self.bits[i] ^= 1
        return {"bits": list(self.bits)}

    def ground_truth_state(self):
        return tuple(self.bits)


class StateChainEnv(GenericEnvironment):
    """Integer counter modulo n; n observable states; alphabet 2."""

    def __init__(self, n_states):
        self.n_states = n_states
        super().__init__(f"j_chain_{n_states}", "scaling_state_count", seed=1,
                         tags=("integer_counter",), parameters={"n_states": n_states})

    def state_space_size(self):
        return self.n_states

    def _define_actions(self):
        return ["next", "back"]

    def _reset_impl(self):
        self.v = 0
        return {"v": self.v}

    def _step_impl(self, a):
        self.v = (self.v + (1 if a == "next" else -1)) % self.n_states
        return {"v": self.v}

    def ground_truth_state(self):
        return self.v


class AlphabetEnv(GenericEnvironment):
    """Fixed 4-state behavioral core exposed through a large grounded action alphabet."""

    def __init__(self, k_actions):
        self.k_actions = k_actions
        super().__init__(f"j_alphabet_{k_actions}", "scaling_alphabet", seed=1,
                         tags=("parameterized_actions",), parameters={"k_actions": k_actions})

    def state_space_size(self):
        return 4

    def _define_actions(self):
        return [f"a_{i}" for i in range(self.k_actions)]

    def _reset_impl(self):
        self.s = 0
        return {"s": self.s}

    def _step_impl(self, a):
        i = int(a.split("_")[1])
        self.s = (self.s + 1 + (i % 3)) % 4
        return {"s": self.s, "via": i}

    def ground_truth_state(self):
        return self.s


class DependencyDepthEnv(GenericEnvironment):
    """Request/poll pipeline whose completion latency equals dependency depth."""

    def __init__(self, depth):
        self.depth = depth
        super().__init__(f"j_dependency_{depth}", "scaling_dependency_depth", seed=1,
                         tags=("compositional_dependency", "delayed_effect"),
                         parameters={"depth": depth})

    def state_space_size(self):
        return self.depth + 3

    def _define_actions(self):
        return ["request", "poll"]

    def _reset_impl(self):
        self.remaining = None
        self.done = False
        return {"status": "idle"}

    def _step_impl(self, a):
        if a == "request":
            if self.remaining is not None:
                return {"status": "pending"}
            self.remaining = self.depth
            self.done = False
            return {"status": "pending"}
        if a == "poll":
            if self.remaining is None:
                return {"status": "done" if self.done else "idle"}
            if self.remaining > 0:
                self.remaining -= 1
                return {"status": "pending"}
            self.remaining = None
            self.done = True
            return {"status": "done"}
        raise ValueError(a)

    def ground_truth_state(self):
        return (self.remaining, self.done)
