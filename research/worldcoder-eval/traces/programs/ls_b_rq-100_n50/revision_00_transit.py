# CRITICAL OUTPUT FORMAT: Reply with exactly one short ```python``` code block only. No prose. Implement `transition(state, action)` in at most 40 lines by parsing the action label compactly (e.g. action.split('('), action.endswith(')')) and using compact rules; do not write one verbose branch per action and do not repeat these comments.
# Interaction bridge state representation
# state is a Python dict with these keys and JSON-compatible value types:
#   queued: int
#   done: int
#   cooldown: int
#   worker_up: bool
#   pending: int
#   processed: int
# action is one of the following strings (the available action labels):
#   enqueue, process, start_worker, stop_worker
# transition(state, action) receives a state dict and an action string and returns a new state dict with all keys.
# reward_func(state, action, next_state) returns (reward: float, done: bool).
# Do not import modules or access files, environment variables, or the network.

# Task objective: complete queued jobs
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
#   queued: int
#   done: int
#   cooldown: int
#   worker_up: bool
#   pending: int
#   processed: int
# action is one of the following strings (the available action labels):
#   enqueue, process, start_worker, stop_worker
# transition(state, action) receives a state dict and an action string and returns a new state dict with all keys.
# reward_func(state, action, next_state) returns (reward: float, done: bool).
# Do not import modules or access files, environment variables, or the network.

# Task objective: complete queued jobs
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
    action_label = action_parts[0].strip()
    action_args = action_parts[1].strip(')').split(',')

    # Update the state based on the action
    if action_label == 'enqueue':
        # Increment the queued job count
        queued = int(state['queued']) + 1
        # Increment the pending job count
        pending = int(state['pending']) + 1
        # Increment the cooldown time
        cooldown = int(state['cooldown']) + 1
    elif action_label == 'process':
        # Increment the processed job count
        processed = int(state['processed']) + 1
        # Decrement the pending job count
        pending = int(state['pending']) - 1
        # Decrement the cooldown time
        cooldown = int(state['cooldown']) - 1
    elif action_label == 'start_worker':
        # Set the worker up
        worker_up = True
    elif action_label == 'stop_worker':
        # Set the worker down
        worker_up = False
    else:
        # Handle unknown action
        raise ValueError(f"Unknown action: {action}")

    # Update the state with the new values
    next_state = {
        'queued': queued,
        'done': state['done'],
        'cooldown': cooldown,
        'worker_up': worker_up,
        'pending': pending,
        'processed': processed
    }

    return next_state

# Example usage
state = {
    'queued': 5,
    'done': 0,
    'cooldown': 10,
    'worker_up': False,
    'pending': 0,
    'processed': 0
}
action = 'enqueue(5, 10, True)'
next_state = transition(state, action)
print(next_state)