def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    if action == 'a':
        next_state = {'last': state['last'], 'x': state['x']}
    elif action == 'reset':
        next_state = {'last': -1, 'x': 0}
    else:
        raise ValueError(f"Invalid action: {action}")
    return next_state
state = {'last': -1, 'x': 0}
action = 'a'
next_state = transition(state, action)