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

# Authorized source inspection (ground-truth environment implementation):
class DistributedWorld(World):
    family = "distributed_workflow"
    def initial(self):
        return [0, 0, 0, True, 0, 0]
    def labels(self):
        return ["enqueue", "process", "start_worker", "stop_worker"]
    def step(self, s, label):
        q, done, cd, worker, pending, processed = s
        if label == "enqueue":
            q += 1; cd += 2
        elif label == "process":
            if not worker or q <= 0: raise Rejected("cannot process")
            if cd > 0:
                cd -= 1
            else:
                q -= 1; done += 1
        elif label == "start_worker":
            if worker: raise Rejected("worker already up")
            worker = True
        elif label == "stop_worker":
            if not worker: raise Rejected("worker already down")
            worker = False
        else: raise ValueError(label)
        return [q, done, cd, worker, q, done]
    def reward(self, s): return float(s[1])
    def terminated(self, s): return False
    def invariants(self, s): return [s[0] >= 0 and s[2] >= 0]
    def spec(self, mode="exact"):
        if mode == "exact":
            qeff = "if cooldown > 0 then queued else queued - 1"
            deff = "if cooldown > 0 then done else done + 1"
            ceff = "if cooldown > 0 then cooldown - 1 else cooldown"
        else:
            qeff = "queued - 1"; deff = "done + 1"; ceff = "cooldown"
        return {
            "name": "rq_dist", "version": 1,
            "variables": [
                {"name": "queued", "kind": "state", "type": "int", "default": 0, "min": 0},
                {"name": "done", "kind": "state", "type": "int", "default": 0, "min": 0},
                {"name": "cooldown", "kind": "state", "type": "int", "default": 0, "min": 0},
                {"name": "worker_up", "kind": "state", "type": "bool", "default": True},
                {"name": "pending", "kind": "derived", "type": "int", "default": 0},
                {"name": "processed", "kind": "derived", "type": "int", "default": 0},
            ],
            "rules": [
                {"target": "pending", "expr": "queued"},
                {"target": "processed", "expr": "done"},
            ],
            "actions": [
                {"name": "enqueue", "effects": [
                    {"target": "queued", "value": "queued + 1"},
                    {"target": "cooldown", "value": "cooldown + 2"}]},
                {"name": "process", "requires": ["worker_up"], "pre": ["queued > 0"], "effects": [
                    {"target": "queued", "value": qeff},
                    {"target": "done", "value": deff},
                    {"target": "cooldown", "value": ceff}]},
                {"name": "start_worker", "pre": ["!worker_up"], "effects": [{"target": "worker_up", "value": "true"}]},
                {"name": "stop_worker", "pre": ["worker_up"], "effects": [{"target": "worker_up", "value": "false"}]},
            ],
            "invariants": ["queued >= 0 && cooldown >= 0"], "reward": "done",
        }
    partial_gap = "process omits delayed retry/cooldown rule"

def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    raise NotImplementedError
def transition(state, action):
    """
    Args:
        state: the state of the environment
        action: the action to be executed
    Returns:
        next_state: the next state of the environment
    """
    # Parse the action label
    action_type = action.split('(')[0].strip()
    
    # Apply the appropriate effect to the state based on the action type
    if action_type == "enqueue":
        next_state = enqueue_worker(state)
    elif action_type == "process":
        next_state = process_worker(state)
    elif action_type == "stop_worker":
        next_state = stop_worker(state)
    else:
        raise ValueError(action)
    
    return next_state

def enqueue_worker(state):
    """
    Args:
        state: the current state of the environment
    Returns:
        next_state: the next state of the environment after enqueuing a job
    """
    q, done, cd, worker, pending, processed = state
    q += 1; cd += 2
    return [q, done, cd, worker, q, done]

def process_worker(state):
    """
    Args:
        state: the current state of the environment
    Returns:
        next_state: the next state of the environment after processing a job
    """
    q, done, cd, worker, pending, processed = state
    if not worker or q <= 0: raise Rejected("cannot process")
    if cd > 0:
        cd -= 1
    else:
        q -= 1; done += 1
    return [q, done, cd, worker, q, done]

def stop_worker(state):
    """
    Args:
        state: the current state of the environment
    Returns:
        next_state: the next state of the environment after stopping the worker
    """
    q, done, cd, worker, pending, processed = state
    if not worker: raise Rejected("worker already down")
    worker = False
    return [q, done, cd, worker, q, done]