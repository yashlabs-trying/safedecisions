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
# Authorized grey-box structural metadata: {"action_labels": ["enqueue", "process", "start_worker", "stop_worker"], "field_types": {"cooldown": "int", "done": "int", "pending": "int", "processed": "int", "queued": "int", "worker_up": "bool"}, "observations_seen": 10, "resets": 2, "state_fields": ["queued", "done", "cooldown", "worker_up", "pending", "processed"]}
# Observed execution logs (action rejected): ["cannot process", "cannot process", "cannot process", "cannot process"]
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    if action == "enqueue":
        next_state = {
            "queued": state["queued"] + 1,
            "done": state["done"],
            "cooldown": state["cooldown"],
            "worker_up": state["worker_up"],
            "pending": state["pending"],
            "processed": state["processed"]
        }
    elif action == "process":
        next_state = {
            "queued": state["queued"],
            "done": state["done"],
            "cooldown": state["cooldown"],
            "worker_up": state["worker_up"],
            "pending": state["pending"],
            "processed": state["processed"] + 1
        }
    elif action == "start_worker":
        next_state = {
            "queued": state["queued"],
            "done": state["done"],
            "cooldown": state["cooldown"],
            "worker_up": False,
            "pending": state["pending"],
            "processed": state["processed"]
        }
    elif action == "stop_worker":
        next_state = {
            "queued": state["queued"],
            "done": state["done"],
            "cooldown": state["cooldown"],
            "worker_up": True,
            "pending": state["pending"],
            "processed": state["processed"]
        }
    else:
        raise ValueError(f"Invalid action: {action}")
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