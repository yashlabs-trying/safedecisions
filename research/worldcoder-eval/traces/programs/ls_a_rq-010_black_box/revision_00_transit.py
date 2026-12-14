# CRITICAL OUTPUT FORMAT: Reply with exactly one short ```python``` code block only. No prose. Implement `transition(state, action)` in at most 40 lines by parsing the action label compactly (e.g. action.split('('), action.endswith(')')) and using compact rules; do not write one verbose branch per action and do not repeat these comments.
# Interaction bridge state representation
# state is a Python dict with these keys and JSON-compatible value types:
#   on_main: bool
#   on_topic: bool
#   has_topic: bool
#   commits_main: int
#   commits_topic: int
#   dirty: bool
#   total_commits: int
#   ahead: bool
# action is one of the following strings (the available action labels):
#   create_topic, checkout_topic, checkout_main, edit, commit, merge, discard
# transition(state, action) receives a state dict and an action string and returns a new state dict with all keys.
# reward_func(state, action, next_state) returns (reward: float, done: bool).
# Do not import modules or access files, environment variables, or the network.
# Task objective: maximize total commits
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    if action == "create_topic":
        return update_state(state, action, {"has_topic": True})
    elif action == "checkout_topic":
        return update_state(state, action, {"on_topic": True})
    elif action == "checkout_main":
        return update_state(state, action, {"on_main": True})
    elif action == "edit":
        return update_state(state, action, {"dirty": True})
    elif action == "commit":
        return update_state(state, action, {"total_commits": state["total_commits"] + 1})
    elif action == "merge":
        return update_state(state, action, {"commits_main": state["commits_main"] + 1})
    elif action == "discard":
        return update_state(state, action, {"dirty": False})
    else:
        raise ValueError(f"Unknown action: {action}")
def update_state(state, action, new_state):
    """
    Args:
        state: the current state of the environment
        action: the action to be executed
        new_state: the new state to be returned
    Returns:
        next_state: the next state of the environment
    """
    return {**state, **new_state}
def reward_func(state, action, next_state):
    """
    Args:
        state: the current state of the environment
        action: the action to be executed
        next_state: the next state of the environment
    Returns:
        (reward: float, done: bool)
    """
    if action == "create_topic":
        return (0, False)
    elif action == "checkout_topic":
        return (0, False)
    elif action == "checkout_main":
        return (0, False)
    elif action == "edit":
        return (0, False)
    elif action == "commit":
        return (1, False)
    elif action == "merge":
        return (1, False)
    elif action == "discard":
        return (0, False)
    else:
        raise ValueError(f"Unknown action: {action}")