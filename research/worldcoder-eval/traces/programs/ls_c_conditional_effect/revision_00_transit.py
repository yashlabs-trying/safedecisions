# CRITICAL OUTPUT FORMAT: Reply with exactly one short ```python``` code block only. No prose. Implement `transition(state, action)` in at most 40 lines by parsing the action label compactly (e.g. action.split('('), action.endswith(')')) and using compact rules; do not write one verbose branch per action and do not repeat these comments.
# Interaction bridge state representation
# state is a Python dict with these keys and JSON-compatible value types:
#   x: int
#   gate: int
# action is one of the following strings (the available action labels):
#   set_gate0, set_gate1, toggle_x
# transition(state, action) receives a state dict and an action string and returns a new state dict with all keys.
# reward_func(state, action, next_state) returns (reward: float, done: bool).
# Do not import modules or access files, environment variables, or the network.
# Task objective: maximize active output
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    if action == "set_gate0":
        return {"gate": 0, "x": state["x"]}
    elif action == "set_gate1":
        return {"gate": 1, "x": state["x"]}
    elif action == "toggle_x":
        return {"gate": state["gate"], "x": 1 - state["x"]}
    else:
        raise ValueError(f"Unknown action: {action}")
# Example usage
state = {"gate": 0, "x": 0}
action = "toggle_x"
next_state = transition(state, action)