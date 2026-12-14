# Define the State and Action Types
State = dict
Action = str
# Define the Transition Function
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    if action == "toggle":
        return {"x": 1 - state["x"]}
    elif action == "pickup":
        return state
    else:
        raise ValueError(f"Unknown action: {action}")
# Define the Reward Function
def reward_func(state, action, next_state):
    """
    Args:
        state: the current state of the environment
        action: the action taken
        next_state: the next state of the environment
    Returns:
        (reward: float, done: bool)
    """
    if action == "toggle":
        if state["x"] == 1:
            return -1.0, True  # Toggle from 1 to 0
        else:
            return 1.0, True   # Toggle from 0 to 1
    elif action == "pickup":
        if state["x"] == 1:
            return 1.0, True   # Pickup from 1
        else:
            return -1.0, True  # Pickup from 0
    else:
        raise ValueError(f"Unknown action: {action}")
state = {"x": 0}
action = "pickup"
next_state = transition(state, action)