def transition(state, action):
    s = dict(state)
    if action == "inc":
        s["n"] = s["n"] + 1
        if s["n"] >= 3:
            s["alarm"] = 1
    elif action == "reset":
        s["n"] = 0
        s["alarm"] = 0
    return s
def reward_func(state, action, next_state):
    return float(next_state["alarm"]), False
def main():
    state = {"alarm": 0, "n": 1}
    action = "inc"
    next_state = transition(state, action)
    print("State:", state)
    print("Next State:", next_state)
    state = {"alarm": 0, "n": 2}
    action = "inc"
    next_state = transition(state, action)
    print("State:", state)
    print("Next State:", next_state)
    state = {"alarm": 0, "n": 2}
    action = "reset"
    next_state = transition(state, action)
    print("State:", state)
    print("Next State:", next_state)