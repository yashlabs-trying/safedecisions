# CRITICAL OUTPUT FORMAT: Reply with exactly one short ```python``` code block only. No prose. Implement `transition(state, action)` in at most 40 lines by parsing the action label compactly (e.g. action.split('('), action.endswith(')')) and using compact rules; do not write one verbose branch per action and do not repeat these comments.
# Interaction bridge state representation
# state is a Python dict with these keys and JSON-compatible value types:
#   db_up: bool
#   api_up: bool
#   replicas: int
#   load: int
#   healthy: bool
#   capacity: int
# action is one of the following strings (the available action labels):
#   start_db, stop_db, start_api, stop_api, scale(0), scale(1), scale(2), scale(3), set_load(0), set_load(1), set_load(2), set_load(3), set_load(4)
# transition(state, action) receives a state dict and an action string and returns a new state dict with all keys.
# reward_func(state, action, next_state) returns (reward: float, done: bool).
# Do not import modules or access files, environment variables, or the network.
# Task objective: make the service healthy
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    if action == "start_db":
        return {"db_up": True, **state}
    elif action == "stop_db":
        return {"db_up": False, **state}
    elif action == "start_api":
        return {"api_up": True, **state}
    elif action == "stop_api":
        return {"api_up": False, **state}
    elif action == "scale(0)":
        return {"replicas": 0, **state}
    elif action == "scale(1)":
        return {"replicas": 1, **state}
    elif action == "scale(2)":
        return {"replicas": 2, **state}
    elif action == "scale(3)":
        return {"replicas": 3, **state}
    elif action == "set_load(0)":
        return {"load": 0, **state}
    elif action == "set_load(1)":
        return {"load": 1, **state}
    elif action == "set_load(2)":
        return {"load": 2, **state}
    elif action == "set_load(3)":
        return {"load": 3, **state}
    elif action == "set_load(4)":
        return {"load": 4, **state}
    else:
        raise ValueError("Invalid action")
# Helper function to calculate the reward
def reward_func(state, action, next_state):
    """
    Args:
        state: the current state of the environment
        action: the action taken
        next_state: the next state of the environment
    Returns:
        (reward: float, done: bool)
    """
    if action == "start_db" or action == "stop_db" or action == "start_api" or action == "stop_api":
        return (0.0, True)
    elif action == "scale(0)" or action == "scale(1)" or action == "scale(2)" or action == "scale(3)" or action == "scale(4)":
        return (1.0, False)
    elif action == "set_load(0)" or action == "set_load(1)" or action == "set_load(2)" or action == "set_load(3)" or action == "set_load(4)":
        if next_state["load"] == state["load"]:
            return (0.0, True)
        else:
            return (1.0, False)
    else:
        raise ValueError("Invalid action")