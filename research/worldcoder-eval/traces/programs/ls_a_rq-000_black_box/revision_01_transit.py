# Interaction bridge state representation
# state is a Python dict with these keys and JSON-compatible value types:
#   f0_exists: bool
#   f1_exists: bool
#   f0_size: int
#   f1_size: int
#   f0_writable: bool
#   f1_writable: bool
#   total_size: int
#   ro_count: int
# action is one of the following strings (the available action labels):
#   write(f0,1), write(f0,2), write(f1,1), write(f1,2), chmod_ro(f0), chmod_ro(f1), chmod_rw(f0), chmod_rw(f1), delete(f0), delete(f1)
# transition(state, action) receives a state dict and an action string and returns a new state dict with all keys.
# reward_func(state, action, next_state) returns (reward: float, done: bool).
# Do not import modules or access files, environment variables, or the network.

# Task objective: maximize total file size
# Response format requirement: reply with exactly one ```python``` code block containing only the required function definition(s). Do not include explanation, prose, or step-by-step reasoning. Keep the code compact and handle all action labels.
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    raise NotImplementedError
# Interaction bridge state representation
# state is a Python dict with these keys and JSON-compatible value types:
#   f0_exists: bool
#   f1_exists: bool
#   f0_size: int
#   f1_size: int
#   f0_writable: bool
#   f1_writable: bool
#   total_size: int
#   ro_count: int
# action is one of the following strings (the available action labels):
#   write(f0,1), write(f0,2), write(f1,1), write(f1,2), chmod_ro(f0), chmod_ro(f1), chmod_rw(f0), chmod_rw(f1), delete(f0), delete(f1)
# transition(state, action) receives a state dict and an action string and returns a new state dict with all keys.
# reward_func(state, action, next_state) returns (reward: float, done: bool).
# Do not import modules or access files, environment variables, or the network.

# Task objective: maximize total file size
# Response format requirement: reply with exactly one ```python``` code block containing only the required function definition(s). Do not include explanation, prose, or step-by-step reasoning. Keep the code compact and handle all action labels.
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    if action == "write(f0,1)":
        if state["f0_exists"]:
            state["f0_size"] += 1
            state["total_size"] += 1
            state["f0_writable"] = True
        else:
            state["f0_exists"] = True
            state["f0_size"] = 1
            state["total_size"] = 1
            state["f0_writable"] = True
    elif action == "write(f0,2)":
        if state["f0_exists"]:
            state["f0_size"] += 2
            state["total_size"] += 2
            state["f0_writable"] = True
        else:
            state["f0_exists"] = True
            state["f0_size"] = 2
            state["total_size"] = 2
            state["f0_writable"] = True
    elif action == "write(f1,1)":
        if state["f1_exists"]:
            state["f1_size"] += 1
            state["total_size"] += 1
            state["f1_writable"] = True
        else:
            state["f1_exists"] = True
            state["f1_size"] = 1
            state["total_size"] = 1
            state["f1_writable"] = True
    elif action == "write(f1,2)":
        if state["f1_exists"]:
            state["f1_size"] += 2
            state["total_size"] += 2
            state["f1_writable"] = True
        else:
            state["f1_exists"] = True
            state["f1_size"] = 2
            state["total_size"] = 2
            state["f1_writable"] = True
    elif action == "chmod_ro(f0)":
        if state["f0_exists"]:
            state["f0_writable"] = False
        else:
            state["f0_exists"] = False
    elif action == "chmod_ro(f1)":
        if state["f1_exists"]:
            state["f1_writable"] = False
        else:
            state["f1_exists"] = False
    elif action == "chmod_rw(f0)":
        if state["f0_exists"]:
            state["f0_writable"] = True
        else:
            state["f0_exists"] = False
    elif action == "chmod_rw(f1)":
        if state["f1_exists"]:
            state["f1_writable"] = True
        else:
            state["f1_exists"] = False
    elif action == "delete(f0)":
        if state["f0_exists"]:
            state["f0_exists"] = False
            state["f0_size"] = 0
            state["total_size"] -= 1
            state["f0_writable"] = False
        else:
            state["f0_exists"] = False
    elif action == "delete(f1)":
        if state["f1_exists"]:
            state["f1_exists"] = False
            state["f1_size"] = 0
            state["total_size"] -= 1
            state["f1_writable"] = False
    else:
        raise ValueError(f"Invalid