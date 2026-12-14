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
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    if action == "patch":
        if state["fixed"]:
            return state
        else:
            return state
    elif action == "configure":
        if state["configured"]:
            return state
        else:
            return state
    elif action == "install_dep":
        if state["dep_ok"]:
            return state
        else:
            return state
    elif action == "run_tests":
        if state["last_pass"]:
            return state
        else:
            return state
    else:
        raise ValueError(f"Unknown action: {action}")
# Example usage
state = {"configured": True, "dep_ok": True, "fixed": True, "last_pass": False, "ready": True, "runs": 1}
action = "patch"
next_state = transition(state, action)