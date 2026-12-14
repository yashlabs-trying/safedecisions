def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    if action == "set_gate1":
        return state
    elif action == "press":
        return state
    elif action == "tick":
        return state
    elif action == "inc":
        return {"alarm": state["alarm"], "n": state["n"] + 1, "x": state["x"]}
    elif action == "set_gate0":
        return state
    elif action == "inc":
        return {"alarm": state["alarm"], "n": state["n"] - 1, "x": state["x"]}
    else:
        raise ValueError(f"Unknown action: {action}")
def reward_func(state, action, next_state):
    """
    Args:
        state: the current state of the environment
        action: the action to be executed
        next_state: the next state of the environment
    Returns:
        (reward: float, done: bool)
    """
    if state["alarm"] == 1 and next_state["alarm"] == 1 and next_state["n"] == 0:
        return (1.0, True)
    else:
        return (0.0, False)
state = {"alarm": 0, "n": 0, "x": 0}
action = "inc"
next_state = transition(state, action)