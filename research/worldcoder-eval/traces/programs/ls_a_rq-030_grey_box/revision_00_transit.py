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

# Authorized grey-box structural metadata: {"action_labels": ["patch", "configure", "install_dep", "run_tests"], "field_types": {"configured": "bool", "dep_ok": "bool", "fixed": "bool", "last_pass": "bool", "ready": "bool", "runs": "int"}, "observations_seen": 10, "resets": 2, "state_fields": ["fixed", "configured", "dep_ok", "last_pass", "runs", "ready"]}

# Observed execution logs (action rejected): ["already fixed", "already configured", "already fixed", "already fixed", "already configured", "already installed"]
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    # Define the transition function for each action
    transition_functions = {
        "patch": lambda state: state,
        "configure": lambda state: state,
        "install_dep": lambda state: state,
        "run_tests": lambda state: {
            **state,
            "runs": state["runs"] + 1,
        },
    }

    # Get the transition function for the given action
    transition_function = transition_functions.get(action, lambda state: state)

    # Apply the transition function to the state
    next_state = transition_function(state)

    return next_state

# Test the code with the provided experiences
def test_transition():
    # Define the initial state
    state = {
        "configured": True,
        "dep_ok": True,
        "fixed": True,
        "last_pass": False,
        "ready": True,
        "runs": 1,
    }

    # Define the actions and their effects
    actions = [
        ("patch", {"configured": True, "dep_ok": True, "fixed": True, "last_pass": False, "ready": True, "runs": 1}),
        ("run_tests", {"configured": False, "dep_ok": False, "fixed": False, "last_pass": False, "ready": False, "runs": 1}),
        ("patch", {"configured": False, "dep_ok": False, "fixed": True, "last_pass": False, "ready": False, "runs": 1}),
        ("install_dep", {"configured": True, "dep_ok": True, "fixed": True, "last_pass": False, "ready": True, "runs": 1}),
        ("configure", {"configured": True, "dep_ok": False, "fixed": True, "last_pass": False, "ready": False, "runs": 1}),
        ("configure", {"configured": True, "dep_ok": False, "fixed": True, "last_pass": False, "ready": False, "runs": 1}),
        ("configure", {"configured": False, "dep_ok": False, "fixed": True, "last_pass": False, "ready": False, "runs": 1}),
    ]

    # Test each action
    for action, expected_next_state in actions:
        next_state = transition(state, action)
        assert next_state == expected_next_state, f"Failed for action {action}: expected {expected_next_state}, got {next_state}"

    print("All tests passed!")

# Run the test function
test_transition()