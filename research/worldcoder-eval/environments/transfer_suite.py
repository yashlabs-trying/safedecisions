"""36 transfer cases across six transformation types (6 seeds each).

Source and target share the same observation schema/interface within each case so that
reusing a source program yields schema-valid predictions; semantic changes then cause
silent negative transfer rather than trivial validation errors.
"""
import random

TYPES = ["action_rename", "parameter_threshold", "capacity_effect",
         "dependency_rewire", "polarity_semantics", "domain_shift"]


def make_cases():
    cases = []
    for ti, ttype in enumerate(TYPES):
        for si in range(6):
            seed = 20261214 + ti * 100 + si
            rng = random.Random(seed)
            cid = f"tr-{ti}-{si}"
            if ttype == "action_rename":
                schema = ["a", "b", "c"]
                types = {"a": "int", "b": "int", "c": "int"}
                actions_src = ["toggle_a", "toggle_b"]
                actions_tgt = ["toggle_x", "toggle_y"]
                init_src = {"a": 0, "b": 0, "c": 0}
                init_tgt = {"a": 0, "b": 0, "c": 0}
                def mk_step(which):
                    def step(s, act):
                        s = dict(s)
                        if which == "src":
                            if act == "toggle_a": s["a"] = 1 - s["a"]
                            elif act == "toggle_b": s["b"] = 1 - s["b"]
                        else:
                            if act == "toggle_x": s["a"] = 1 - s["a"]
                            elif act == "toggle_y": s["b"] = 1 - s["b"]
                        s["c"] = s["a"] + s["b"]
                        return s
                    return step
                code_src = '''def transition(state, action):
    s = dict(state)
    if action == "toggle_a":
        s["a"] = 1 - s["a"]
    elif action == "toggle_b":
        s["b"] = 1 - s["b"]
    s["c"] = s["a"] + s["b"]
    return s
def reward_func(state, action, next_state):
    return float(next_state["c"]), False
'''
                code_tgt = code_src.replace("toggle_a", "toggle_x").replace("toggle_b", "toggle_y")
                code_invalid = code_src.replace('s["c"] = s["a"] + s["b"]', 's["c"] = s["a"] - s["b"]')
                reward = lambda s: float(s["c"])
                cases.append(dict(id=cid, transfer_type=ttype, seed=seed, schema=schema, key_types=types,
                                  actions_src=actions_src, actions_tgt=actions_tgt,
                                  init_src=init_src, init_tgt=init_tgt, step_src=mk_step("src"),
                                  step_tgt=mk_step("tgt"), reward_src=reward, reward_tgt=reward,
                                  code_src=code_src, code_tgt=code_tgt, code_invalid=code_invalid,
                                  mission="maximize termination count"))
            elif ttype == "parameter_threshold":
                thr_s = rng.randint(2, 4)
                thr_t = thr_s + rng.choice([1, 2])
                schema = ["n", "alarm"]
                types = {"n": "int", "alarm": "int"}
                actions = ["inc", "reset"]
                init = {"n": 0, "alarm": 0}
                def mk_step(thr):
                    def step(s, act):
                        s = dict(s)
                        if act == "inc":
                            s["n"] += 1
                        elif act == "reset":
                            s["n"] = 0
                        s["alarm"] = 1 if s["n"] >= thr else 0
                        return s
                    return step
                def mk_code(thr):
                    return f'''def transition(state, action):
    s = dict(state)
    if action == "inc":
        s["n"] = s["n"] + 1
    elif action == "reset":
        s["n"] = 0
    s["alarm"] = 1 if s["n"] >= {thr} else 0
    return s
def reward_func(state, action, next_state):
    return float(next_state["alarm"]), False
'''
                reward = lambda s: float(s["alarm"])
                code_src, code_tgt = mk_code(thr_s), mk_code(thr_t)
                code_invalid = mk_code(thr_t + 1)
                cases.append(dict(id=cid, transfer_type=ttype, seed=seed, schema=schema, key_types=types,
                                  actions_src=actions, actions_tgt=actions, init_src=init, init_tgt=init,
                                  step_src=mk_step(thr_s), step_tgt=mk_step(thr_t),
                                  reward_src=reward, reward_tgt=reward, code_src=code_src,
                                  code_tgt=code_tgt, code_invalid=code_invalid,
                                  mission="trigger the alarm counter"))
            elif ttype == "capacity_effect":
                cap_s = rng.randint(1, 3)
                cap_t = cap_s + rng.randint(1, 2)
                schema = ["s0", "s1", "total"]
                types = {"s0": "int", "s1": "int", "total": "int"}
                actions = ["inc0", "inc1", "clear"]
                init = {"s0": 0, "s1": 0, "total": 0}
                def mk_step(cap):
                    def step(s, act):
                        s = dict(s)
                        if act == "clear":
                            s["s0"] = 0; s["s1"] = 0
                        elif act == "inc0" and s["s0"] < cap:
                            s["s0"] += 1
                        elif act == "inc1" and s["s1"] < cap:
                            s["s1"] += 1
                        s["total"] = s["s0"] + s["s1"]
                        return s
                    return step
                def mk_code(cap):
                    return f'''def transition(state, action):
    s = dict(state)
    if action == "clear":
        s["s0"] = 0
        s["s1"] = 0
    elif action == "inc0" and s["s0"] < {cap}:
        s["s0"] = s["s0"] + 1
    elif action == "inc1" and s["s1"] < {cap}:
        s["s1"] = s["s1"] + 1
    s["total"] = s["s0"] + s["s1"]
    return s
def reward_func(state, action, next_state):
    return float(next_state["total"]), False
'''
                reward = lambda s: float(s["total"])
                code_src, code_tgt = mk_code(cap_s), mk_code(cap_t)
                code_invalid = mk_code(cap_t - 1)
                cases.append(dict(id=cid, transfer_type=ttype, seed=seed, schema=schema, key_types=types,
                                  actions_src=actions, actions_tgt=actions, init_src=init, init_tgt=init,
                                  step_src=mk_step(cap_s), step_tgt=mk_step(cap_t),
                                  reward_src=reward, reward_tgt=reward, code_src=code_src,
                                  code_tgt=code_tgt, code_invalid=code_invalid,
                                  mission="fill the two storage slots"))
            elif ttype == "dependency_rewire":
                schema = ["a", "b", "c", "ready"]
                types = {k: "int" for k in schema}
                actions = ["set_a", "set_b", "set_c", "enable"]
                init = {k: 0 for k in schema}
                def mk_step(dep):
                    def step(s, act):
                        s = dict(s)
                        if act.startswith("set_"):
                            s[act[-1]] = 1
                        elif act == "enable":
                            if s["a"] == 1 and s[dep] == 1:
                                s["ready"] = 1
                        return s
                    return step
                def mk_code(dep):
                    return f'''def transition(state, action):
    s = dict(state)
    if action == "set_a":
        s["a"] = 1
    elif action == "set_b":
        s["b"] = 1
    elif action == "set_c":
        s["c"] = 1
    elif action == "enable":
        if s["a"] == 1 and s["{dep}"] == 1:
            s["ready"] = 1
    return s
def reward_func(state, action, next_state):
    return float(next_state["ready"]), False
'''
                dep_s, dep_t = "b", "c"
                reward = lambda s: float(s["ready"])
                code_src, code_tgt = mk_code(dep_s), mk_code(dep_t)
                code_invalid = mk_code(dep_s)  # same as source: invalid prior for target
                cases.append(dict(id=cid, transfer_type=ttype, seed=seed, schema=schema, key_types=types,
                                  actions_src=actions, actions_tgt=actions, init_src=init, init_tgt=init,
                                  step_src=mk_step(dep_s), step_tgt=mk_step(dep_t),
                                  reward_src=reward, reward_tgt=reward, code_src=code_src,
                                  code_tgt=code_tgt, code_invalid=code_invalid,
                                  mission="make the unit ready"))
            elif ttype == "polarity_semantics":
                schema = ["active", "count"]
                types = {"active": "int", "count": "int"}
                actions = ["set0", "set1"]
                init = {"active": rng.randint(0, 1), "count": 0}
                def mk_step(inv):
                    def step(s, act):
                        s = dict(s)
                        if act == "set0":
                            s["active"] = 1 if inv else 0
                        elif act == "set1":
                            s["active"] = 0 if inv else 1
                        s["count"] += 1
                        return s
                    return step
                def mk_code(inv):
                    v0 = 1 if inv else 0
                    v1 = 0 if inv else 1
                    return f'''def transition(state, action):
    s = dict(state)
    if action == "set0":
        s["active"] = {v0}
    elif action == "set1":
        s["active"] = {v1}
    s["count"] = s["count"] + 1
    return s
def reward_func(state, action, next_state):
    return float(next_state["active"]), False
'''
                reward = lambda s: float(s["active"])
                code_src, code_tgt = mk_code(False), mk_code(True)
                code_invalid = mk_code(False)
                cases.append(dict(id=cid, transfer_type=ttype, seed=seed, schema=schema, key_types=types,
                                  actions_src=actions, actions_tgt=actions, init_src=init, init_tgt=dict(init),
                                  step_src=mk_step(False), step_tgt=mk_step(True),
                                  reward_src=reward, reward_tgt=reward, code_src=code_src,
                                  code_tgt=code_tgt, code_invalid=code_invalid,
                                  mission="actuate the binary control"))
            else:  # domain_shift
                add_s = rng.randint(1, 3)
                add_t = add_s + rng.randint(1, 2)
                schema = ["exists", "size", "total", "locked"]
                types = {"exists": "int", "size": "int", "total": "int", "locked": "int"}
                actions = ["write", "lock", "unlock", "delete"]
                init = {"exists": 0, "size": 0, "total": 0, "locked": 0}
                def mk_step(add, lock_blocks=True):
                    def step(s, act):
                        s = dict(s)
                        if act == "lock":
                            s["locked"] = 1
                        elif act == "unlock":
                            s["locked"] = 0
                        elif act == "delete":
                            s["exists"] = 0; s["size"] = 0
                        elif act == "write":
                            if not (lock_blocks and s["locked"]):
                                s["exists"] = 1
                                s["size"] = (s["size"] if s["exists"] else 0) + add
                        s["total"] = s["size"]
                        return s
                    return step
                def mk_code(add, lock_blocks=True):
                    cond = ' and not s["locked"]' if lock_blocks else ''
                    return f'''def transition(state, action):
    s = dict(state)
    if action == "lock":
        s["locked"] = 1
    elif action == "unlock":
        s["locked"] = 0
    elif action == "delete":
        s["exists"] = 0
        s["size"] = 0
    elif action == "write":
        if not s["exists"]{cond}:
            s["exists"] = 1
            s["size"] = {add}
        elif not s["locked"]:
            s["size"] = s["size"] + {add}
    s["total"] = s["size"]
    return s
def reward_func(state, action, next_state):
    return float(next_state["total"]), False
'''
                reward = lambda s: float(s["total"])
                code_src, code_tgt = mk_code(add_s, True), mk_code(add_t, True)
                code_invalid = mk_code(add_t, False)
                cases.append(dict(id=cid, transfer_type=ttype, seed=seed, schema=schema, key_types=types,
                                  actions_src=actions, actions_tgt=actions, init_src=init, init_tgt=init,
                                  step_src=mk_step(add_s, True), step_tgt=mk_step(add_t, True),
                                  reward_src=reward, reward_tgt=reward, code_src=code_src,
                                  code_tgt=code_tgt, code_invalid=code_invalid,
                                  mission="maximize stored document size"))
    return cases
