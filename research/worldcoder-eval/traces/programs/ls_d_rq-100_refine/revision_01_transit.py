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
    # Define the transition function
    def enqueue(state):
        return {
            "queued": state["queued"] + 1,
            "done": state["done"],
            "cooldown": state["cooldown"],
            "worker_up": state["worker_up"],
            "pending": state["pending"],
            "processed": state["processed"]
        }
    def process(state):
        return {
            "queued": state["queued"],
            "done": state["done"],
            "cooldown": state["cooldown"],
            "worker_up": state["worker_up"],
            "pending": state["pending"] - 1,
            "processed": state["processed"] + 1
        }
    def start_worker(state):
        return {
            "queued": state["queued"],
            "done": state["done"],
            "cooldown": state["cooldown"],
            "worker_up": state["worker_up"],
            "pending": state["pending"],
            "processed": state["processed"]
        }
    def stop_worker(state):
        return {
            "queued": state["queued"],
            "done": state["done"],
            "cooldown": state["cooldown"],
            "worker_up": False,
            "pending": state["pending"],
            "processed": state["processed"]
        }
    # Map actions to their corresponding transition functions
    action_to_transition = {
        "enqueue": enqueue,
        "process": process,
        "start_worker": start_worker,
        "stop_worker": stop_worker
    }
    # Get the transition function for the given action
    transition_func = action_to_transition.get(action, None)
    # If the action is not recognized, return the current state
    if transition_func is None:
        return state
    # Apply the transition function to the current state
    next_state = transition_func(state)
    return next_state
# Example usage
state = {
    "queued": 3,
    "done": 0,
    "cooldown": 0,
    "worker_up": True,
    "pending": 0,
    "processed": 0
}
action = "enqueue"
next_state = transition(state, action)