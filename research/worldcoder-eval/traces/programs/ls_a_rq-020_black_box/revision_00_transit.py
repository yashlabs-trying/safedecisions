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
    action_label = action_parts[0]
    action_args = action_parts[1].rstrip(')')
    # Handle different actions
    if action_label == 'add':
        i = int(action_args)
        if i == 0:
            return add_i0(state)
        elif i == 1:
            return add_i1(state)
        elif i == 2:
            return add_i2(state)
        elif i == 3:
            return add_i3(state)
    elif action_label == 'remove':
        return remove_i2(state)
    elif action_label == 'set_qty':
        i = int(action_args)
        if i == 0:
            return set_qty_i0(state)
        elif i == 1:
            return set_qty_i1(state)
        elif i == 2:
            return set_qty_i2(state)
        elif i == 3:
            return set_qty_i3(state)
    elif action_label == 'drop_user':
        return drop_user(state)
    elif action_label == 'add_user':
        return add_user(state)
    # Default case: nothing happened
    return state
def add_i0(state):
    if state['i0_exists']:
        return state
    else:
        state['i0_exists'] = True
        state['i0_qty'] = 1
        state['row_count'] += 1
        state['total_qty'] += 1
        return state
def add_i1(state):
    if state['i1_exists']:
        return state
    else:
        state['i1_exists'] = True
        state['i1_qty'] = 1
        state['row_count'] += 1
        state['total_qty'] += 1
        return state
def add_i2(state):
    if state['i2_exists']:
        return state
    else:
        state['i2_exists'] = True
        state['i2_qty'] = 1
        state['row_count'] += 1
        state['total_qty'] += 1
        return state
def add_i3(state):
    if state['i3_exists']:
        return state
    else:
        state['i3_exists'] = True
        state['i3_qty'] = 1
        state['row_count'] += 1
        state['total_qty'] += 1
        return state
def remove_i2(state):
    if not state['i2_exists']:
        return state
    else:
        state['i2_exists'] = False
        state['row_count'] -= 1
        state['total_qty'] -= 1
        return state
def set_qty_i0(state):
    if state['i0_exists']:
        state['i0_qty'] = int(state['i0_qty']) + 1
        state['total_qty'] += 1
        return state
    else:
        return state
def set_qty_i1(state):
    if state['i1_exists']:
        state['i1_qty'] = int(state['i1_qty']) + 1
        state['total_qty'] += 1
        return state
    else:
        return state
def set_qty_i2(state):
    if state['i2_exists']:
        state['i2_qty'] = int(state['i2_qty']) + 1
        state['total_qty'] += 1
        return state
    else:
        return state
def set_qty_i3(state):
    if state['i3_exists']:
        state['i3_qty'] = int(state['i3_qty']) + 1
        state['total_qty'] += 1
        return state
    else:
        return state
def drop_user(state):
    return state
def add_user(state):
    return state