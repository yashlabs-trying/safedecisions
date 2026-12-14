# CRITICAL OUTPUT FORMAT: Reply with exactly one short ```python``` code block only. No prose. Implement `transition(state, action)` in at most 40 lines by parsing the action label compactly (e.g. action.split('('), action.endswith(')')) and using compact rules; do not write one verbose branch per action and do not repeat these comments.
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
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    raise NotImplementedError
# CRITICAL OUTPUT FORMAT: Reply with exactly one short ```python``` code block only. No prose. Implement `transition(state, action)` in at most 40 lines by parsing the action label compactly (e.g. action.split('('), action.endswith(')')) and using compact rules; do not write one verbose branch per action and do not repeat these comments.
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
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    # Parse the action label
    action_parts = action.split('(')
    action_type = action_parts[0]
    action_args = action_parts[1].split(')')[0]
    
    # Update the state based on the action
    if action_type == 'write':
        f, size = action_args.split(',')
        if f == 'f0':
            state['f0_exists'] = True
            state['f0_size'] = int(size)
            state['f0_writable'] = True
        elif f == 'f1':
            state['f1_exists'] = True
            state['f1_size'] = int(size)
            state['f1_writable'] = True
    elif action_type == 'chmod_ro':
        f = action_args
        if f == 'f0':
            state['f0_writable'] = False
        elif f == 'f1':
            state['f1_writable'] = False
    elif action_type == 'chmod_rw':
        f = action_args
        if f == 'f0':
            state['f0_writable'] = True
        elif f == 'f1':
            state['f1_writable'] = True
    elif action_type == 'delete':
        f = action_args
        if f == 'f0':
            state['f0_exists'] = False
            state['f0_size'] = 0
            state['f0_writable'] = False
        elif f == 'f1':
            state['f1_exists'] = False
            state['f1_size'] = 0
            state['f1_writable'] = False
    
    # Calculate the reward
    total_size_before = state['total_size']
    total_size_after = state['total_size']
    if 'f0_size' in state:
        total_size_after += int(state['f0_size'])
    if 'f1_size' in state:
        total_size_after += int(state['f1_size'])
    reward = total_size_after - total_size_before
    
    # Determine if the episode is done
    done = False
    
    return next_state, reward, done

# Example usage
state = {"f0_exists": False, "f0_size": 0, "f0_writable": False, "f1_exists": False, "f1_size": 0, "f1_writable": False, "ro_count": 0, "total_size": 0}
action = "write(f0,2)"
next_state, reward, done = transition(state, action)
print(f"Next state: {next_state}")
print(f"Reward: {reward}")
print(f"Done: {done}")