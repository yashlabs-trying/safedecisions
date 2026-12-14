def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    if action == "toggle_x":
        return toggle_x(state)
    elif action == "toggle_y":
        return toggle_y(state)
    else:
        raise ValueError(f"Invalid action: {action}")
def toggle_x(state):
    """
    Args:
        state: the state of the environment
    Returns:
        next_state: the next state of the environment
    """
    next_state = state.copy()
    next_state["a"] = 1 - state["a"]
    next_state["c"] = 1 - state["c"]
    return next_state
def toggle_y(state):
    """
    Args:
        state: the state of the environment
    Returns:
        next_state: the next state of the environment
    """
    next_state = state.copy()
    next_state["b"] = 1 - state["b"]
    next_state["c"] = 1 - state["c"]
    return next_state
# Example usage
state = {"a": 1, "b": 0, "c": 1}
action = "toggle_x"