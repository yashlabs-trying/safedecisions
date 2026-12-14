def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    next_state = state.copy()
    if action.startswith("write"):
        file, size = action.split('(')[1].split(',')
        file = file.strip(')')
        size = int(size.strip())
        if file == "f0":
            next_state["f0_exists"] = True
            next_state["f0_size"] = size
            next_state["f0_writable"] = True
            next_state["total_size"] += size
        elif file == "f1":
            next_state["f1_exists"] = True
            next_state["f1_size"] = size
            next_state["f1_writable"] = True
            next_state["total_size"] += size
    elif action.startswith("chmod_ro"):
        file = action.split('(')[1].strip(')')
        if file == "f0":
            next_state["f0_writable"] = False
        elif file == "f1":
            next_state["f1_writable"] = False
    elif action.startswith("chmod_rw"):
        file = action.split('(')[1].strip(')')
        if file == "f0":
            next_state["f0_writable"] = True
        elif file == "f1":
            next_state["f1_writable"] = True
    elif action.startswith("delete"):
        file = action.split('(')[1].strip(')')
        if file == "f0":
            next_state["f0_exists"] = False
            next_state["f0_size"] = 0
            next_state["f0_writable"] = False
            next_state["total_size"] -= state["f0_size"]
        elif file == "f1":
            next_state["f1_exists"] = False
            next_state["f1_size"] = 0
            next_state["f1_writable"] = False
            next_state["total_size"] -= state["f1_size"]
    return next_state