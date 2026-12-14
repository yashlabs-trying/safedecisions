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
        return update_state(state, {"fixed": True})
    elif action == "configure":
        return update_state(state, {"configured": True})
    elif action == "install_dep":
        return update_state(state, {"dep_ok": True})
    elif action == "run_tests":
        return update_state(state, {"last_pass": True})
    else:
        return state
def update_state(state, changes):
    """
    Args:
        state: the current state of the environment
        changes: a dictionary containing the changes to be made to the state
    Returns:
        next_state: the next state of the environment
    """
    next_state = state.copy()
    next_state.update(changes)
    return next_state
def reward_func(state, action, next_state):
    """
    Args:
        state: the current state of the environment
        action: the action to be executed
        next_state: the next state of the environment
    Returns:
        (reward: float, done: bool)
    """
    if action == "patch":
        if next_state["fixed"]:
            return (1.0, True)
        else:
            return (0.0, False)
    elif action == "configure":
        if next_state["configured"]:
            return (1.0, True)
        else:
            return (0.0, False)
    elif action == "install_dep":
        if next_state["dep_ok"]:
            return (1.0, True)
        else:
            return (0.0, False)
    elif action == "run_tests":
        if next_state["last_pass"]:
            return (1.0, True)
        else:
            return (0.0, False)
    else:
        return (0.0, False)
# Main function to call the transition function
def main():
    state = {"configured": False, "dep_ok": False, "fixed": true, "last_pass": False, "ready": False, "runs": 1}
    action = "patch"
    next_state = transition(state, action)
    print(f"Next state: {next_state}")