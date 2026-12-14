# CRITICAL OUTPUT FORMAT: Reply with exactly one short ```python``` code block only. No prose. Implement `transition(state, action)` in at most 40 lines by parsing the action label compactly (e.g. action.split('('), action.endswith(')')) and using compact rules; do not write one verbose branch per action and do not repeat these comments.
# Interaction bridge state representation
# state is a Python dict with these keys and JSON-compatible value types:
#   fixed: bool
#   configured: bool
#   dep_ok: bool
#   last_pass: bool
#   runs: int
#   ready: bool
# action is one of the following strings (the available action labels):
#   patch, configure, install_dep, run_tests
# transition(state, action) receives a state dict and an action string and returns a new state dict with all keys.
# reward_func(state, action, next_state) returns (reward: float, done: bool).
# Do not import modules or access files, environment variables, or the network.

# Task objective: make the software ready and tests pass

# Authorized grey-box structural metadata: {"action_labels": ["patch", "configure", "install_dep", "run_tests"], "field_types": {"configured": "bool", "dep_ok": "bool", "fixed": "bool", "last_pass": "bool", "ready": "bool", "runs": "int"}, "observations_seen": 10, "resets": 2, "state_fields": ["fixed", "configured", "dep_ok", "last_pass", "runs", "ready"]}

# Observed execution logs (action rejected): ["already fixed", "already configured", "already fixed", "already fixed", "already configured", "already installed"]

# Authorized source inspection (ground-truth environment implementation):
class SWEWorld(World):
    family = "software_python"
    def initial(self):
        return [False, False, False, False, 0, False]
    def labels(self):
        return ["patch", "configure", "install_dep", "run_tests"]
    def step(self, s, label):
        fixed, configured, dep, last, runs, ready = s
        if label == "patch":
            if fixed: raise Rejected("already fixed")
            fixed = True
        elif label == "configure":
            if configured: raise Rejected("already configured")
            configured = True
        elif label == "install_dep":
            if dep: raise Rejected("already installed")
            dep = True
        elif label == "run_tests":
            runs += 1
            last = fixed and configured and dep
        else: raise ValueError(label)
        return [fixed, configured, dep, last, runs, fixed and configured and dep]
    def reward(self, s): return 1.0 if s[3] else 0.0
    def terminated(self, s): return False
    def invariants(self, s): return [s[4] >= 0]
    def spec(self, mode="exact"):
        last_expr = "fixed && configured && dep_ok" if mode == "exact" else "fixed && dep_ok"
        ready_expr = "fixed && configured && dep_ok"
        return {
            "name": "rq_swe", "version": 1,
            "variables": [
                {"name": "fixed", "kind": "state", "type": "bool", "default": False},
                {"name": "configured", "kind": "state", "type": "bool", "default": False},
                {"name": "dep_ok", "kind": "state", "type": "bool", "default": False},
                {"name": "last_pass", "kind": "state", "type": "bool", "default": False},
                {"name": "runs", "kind": "state", "type": "int", "default": 0, "min": 0},
                {"name": "ready", "kind": "derived", "type": "bool", "default": False},
            ],
            "rules": [{"target": "ready", "expr": ready_expr}],
            "actions": [
                {"name": "patch", "pre": ["!fixed"], "effects": [{"target": "fixed", "value": "true"}]},
                {"name": "configure", "pre": ["!configured"], "effects": [{"target": "configured", "value": "true"}]},
                {"name": "install_dep", "pre": ["!dep_ok"], "effects": [{"target": "dep_ok", "value": "true"}]},
                {"name": "run_tests", "effects": [
                    {"target": "runs", "value": "runs + 1"},
                    {"target": "last_pass", "value": last_expr}]},
            ],
            "invariants": ["runs >= 0"], "reward": "if last_pass then 1.0 else 0.0",
        }
    partial_gap = "run_tests omits configured dependency from predicted pass"

def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    raise NotImplementedError
# CRITICAL OUTPUT FORMAT: Reply with exactly one short ```python``` code block only. No prose. Implement `transition(state, action)` in at most 40 lines by parsing the action label compactly (e.g. action.split('('), action.endswith(')')) and using compact rules; do not write one verbose branch per action and do not repeat these comments.
# Interaction bridge state representation
# state is a Python dict with these keys and JSON-compatible value types:
#   fixed: bool
#   configured: bool
#   dep_ok: bool
#   last_pass: bool
#   runs: int
#   ready: bool
# action is one of the following strings (the available action labels):
#   patch, configure, install_dep, run_tests
# transition(state, action) receives a state dict and an action string and returns a new state dict with all keys.
# reward_func(state, action, next_state) returns (reward: float, done: bool).
# Do not import modules or access files, environment variables, or the network.

# Task objective: make the software ready and tests pass

# Authorized grey-box structural metadata: {"action_labels": ["patch", "configure", "install_dep", "run_tests"], "field_types": {"configured": "bool", "dep_ok": "bool", "fixed": "bool", "last_pass": "bool", "runs": "int"}, "observations_seen": 10, "resets": 2, "state_fields": ["fixed", "configured", "dep_ok", "last_pass", "runs", "ready"]}

# Observed execution logs (action rejected): ["already fixed", "already configured", "already fixed", "already fixed", "already configured", "already installed"]

# Authorized source inspection (ground-truth environment implementation):
class SWEWorld(World):
    family = "software_python"
    def initial(self):
        return [False, False, False, False, 0, False]
    def labels(self):
        return ["patch", "configure", "install_dep", "run_tests"]
    def step(self, s, label):
        fixed, configured, dep, last, runs, ready = s
        if label == "patch":
            if fixed: raise Rejected("already fixed")
            fixed = True
        elif label == "configure":
            if configured: raise Rejected("already configured")
            configured = True
        elif label == "install_dep":
            if dep: raise Rejected("already installed")
            dep = True
        elif label == "run_tests":
            runs += 1
            last = fixed and configured and dep
        else: raise ValueError(label)
        return [fixed, configured, dep, last, runs, fixed and configured and dep]
    def reward(self, s): return 1.0 if s[3] else 0.0
    def terminated(self, s): return False
    def invariants(self, s): return [s[4] >= 0]
    def spec(self, mode="exact"):
        last_expr = "fixed && configured && dep_ok" if mode == "exact" else "fixed && dep_ok"
        ready_expr = "fixed && configured && dep_ok"
        return {
            "name": "rq_swe", "version": 1,
            "variables": [
                {"name": "fixed", "kind": "state", "type": "bool", "default": False},
                {"name": "configured", "kind": "state", "type": "bool", "default": False},
                {"name": "dep_ok", "kind": "state", "type": "bool", "default": False},
                {"name": "last_pass", "kind": "state", "type": "bool", "default": False},
                {"name": "runs", "kind": "state", "type": "int", "default": 0, "min": 0},
                {"name": "ready", "kind": "derived", "type": "bool", "default": False},
            ],
            "rules": [{"target": "ready", "expr": ready_expr}],
            "actions": [
                {"name": "patch", "pre": ["!fixed"], "effects": [{"target": "fixed", "value": "true"}]},
                {"name": "configure", "pre": ["!configured"], "effects": [{"target": "configured", "value": "true"}]},
                {"name": "install_dep", "pre": ["!dep_ok"], "effects": [{"target": "dep_ok", "value": "true"}]},
                {"name": "run_tests", "effects": [
                    {"target": "runs", "value": "runs + 1"},
                    {"target": "last_pass", "value": last_expr}]},
            ],
            "invariants": ["runs >= 0"], "reward": "if last_pass then 1.0 else 0.0",
        }
    partial_gap = "run_tests omits configured dependency from predicted pass"

def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    fixed, configured, dep, last, runs, ready = state
    if action == "patch":
        if fixed: raise Rejected("already fixed")
        fixed = True
    elif action == "configure":
        if configured: raise Rejected("already configured")
        configured = True
    elif action == "