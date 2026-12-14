"""36 frozen lightweight environments for the Schema bridge evaluation.

Observation is a raw numeric vector; action names are opaque. Ground-truth logic
lives only here, never in a prompt or in the generated model's working directory.
"""
import random, hashlib, json


class Env:
    family = "base"
    def __init__(self, family, idx, seed):
        self.family = family; self.idx = idx; self.seed = seed
        self.params = self._params(random.Random(seed))
        self.state = self._initial()
    def _params(self, rng): return {}
    def _initial(self): raise NotImplementedError
    def _step(self, op): raise NotImplementedError
    def _obs(self): raise NotImplementedError
    def observe(self):
        return [int(x) if isinstance(x, bool) else x for x in self._obs()]
    def actions(self): return sorted(self.action_to_op)
    def _init_actions(self, ops):
        rng = random.Random(self.seed + 777)
        perm = list(range(len(ops))); rng.shuffle(perm)
        self.action_to_op = {f"a{i}": ops[p] for i, p in enumerate(perm)}
        self.op_to_action = {v: k for k, v in self.action_to_op.items()}
    def step(self, action):
        op = self.action_to_op.get(action)
        if op is not None:
            self._step(op)
        return self.observe(), None, False


class StateMachine(Env):
    family = "unknown_state_machine"
    def _params(self, rng):
        return dict(cycle=rng.choice([2, 3, 4]), inc=rng.choice([[1, 2, 3], [2, 1, 2], [1, 3, 2]]),
                    pulse_when=rng.randrange(3), light_flip=rng.choice([1, 2]))
    def _init_actions(self, ops): super()._init_actions(["tick", "pulse", "reset"])
    def __init__(self, family, idx, seed):
        super().__init__(family, idx, seed)
        self._init_actions(None)
    def _initial(self): return dict(total=0, mode=0, light=0)
    def _step(self, op):
        s = self.state; p = self.params
        if op == "reset": s.update(total=0, mode=0, light=0); return
        if op == "tick":
            s["total"] += p["inc"][s["mode"] % len(p["inc"])]
            s["mode"] = (s["mode"] + 1) % p["cycle"]
        elif op == "pulse":
            if s["mode"] == p["pulse_when"]:
                s["light"] ^= 1
            s["mode"] = (s["mode"] + 1) % p["cycle"]
    def _obs(self):
        s = self.state; return [s["total"] % 7, s["light"], s["total"] // 7]


class FileSystemEnv(Env):
    family = "filesystem"
    def _params(self, rng): return dict(ro=rng.choice([0, 1]))
    def _init_actions(self, ops): super()._init_actions(["write0_1", "write0_2", "write1_1", "chmod_ro0", "chmod_rw0", "delete0", "delete1"])
    def __init__(self, family, idx, seed):
        super().__init__(family, idx, seed); self._init_actions(None)
    def _initial(self):
        p = self.params
        return dict(ex=[True, self.idx % 2 == 0], size=[1, 2 if self.idx % 2 == 0 else 0],
                    wr=[p["ro"] == 0, True])
    def _step(self, op):
        s = self.state
        if op.startswith("write"):
            i = int(op[5]); n = int(op[7])
            if not s["ex"][i]: s["ex"][i] = True; s["size"][i] = n; s["wr"][i] = True
            elif s["wr"][i]: s["size"][i] += n
        elif op.startswith("chmod_ro"):
            if s["ex"][0]: s["wr"][0] = False
        elif op.startswith("chmod_rw"):
            if s["ex"][0]: s["wr"][0] = True
        elif op.startswith("delete"):
            i = int(op[-1])
            if s["ex"][i]: s["ex"][i] = False; s["size"][i] = 0; s["wr"][i] = False
    def _obs(self):
        s = self.state
        return [s["ex"][0], s["size"][0], s["wr"][0], s["ex"][1], s["size"][1], s["wr"][1], sum(s["size"])]


class DatabaseEnv(Env):
    family = "databases"
    def _params(self, rng): return dict(trigger=rng.choice(["set0_bumps1", "set1_bumps0", "remove0_audit"]), audit=rng.choice([True, False]))
    def _init_actions(self, ops): super()._init_actions(["add0_2", "add1_3", "set0_1", "set1_2", "remove0", "remove1", "disable_user", "enable_user"])
    def __init__(self, family, idx, seed):
        super().__init__(family, idx, seed); self._init_actions(None)
    def _initial(self):
        return dict(ex=[True, False], qty=[1, 0], user=True, audit=0)
    def _step(self, op):
        s = self.state; p = self.params
        if op == "disable_user":
            s["user"] = False; return
        if op == "enable_user":
            s["user"] = True; return
        if op.startswith("add"):
            i = int(op[3]); q = int(op[5])
            if s["user"] and not s["ex"][i]:
                s["ex"][i] = True; s["qty"][i] = q
        elif op.startswith("set"):
            i = int(op[3]); q = int(op[5])
            if s["ex"][i]:
                s["qty"][i] = q
                if p["trigger"] == f"set{i}_bumps{1-i}" and s["ex"][1-i]:
                    s["qty"][1-i] += 1
                s["audit"] += 1
        elif op.startswith("remove"):
            i = int(op[-1])
            if s["ex"][i]:
                s["ex"][i] = False; s["qty"][i] = 0
                if p["trigger"] == f"remove{i}_audit":
                    s["audit"] += 1
    def _obs(self):
        s = self.state
        base = [s["ex"][0], s["qty"][0], s["ex"][1], s["qty"][1], sum(s["qty"]), s["user"]]
        return base + ([s["audit"]] if self.params["audit"] else [])


class SoftwareEnv(Env):
    family = "software_systems"
    def _params(self, rng): return dict(latency=rng.choice([0, 1, 2]), need_cfg=rng.choice([True, False]))
    def _init_actions(self, ops): super()._init_actions(["patch", "configure", "install_dep", "run_tests", "reset_cache"])
    def __init__(self, family, idx, seed):
        super().__init__(family, idx, seed); self._init_actions(None)
    def _initial(self):
        return dict(fixed=False, cfg=False, dep=False, pending=0, last=0, runs=0)
    def _step(self, op):
        s = self.state; p = self.params
        if op == "patch" and not s["fixed"]: s["fixed"] = True
        elif op == "configure" and not s["cfg"]: s["cfg"] = True; s["pending"] = p["latency"]
        elif op == "install_dep" and not s["dep"]: s["dep"] = True
        elif op == "reset_cache": s["pending"] = 0
        elif op == "run_tests":
            s["runs"] += 1
            ok = s["fixed"] and s["dep"] and (s["cfg"] or not p["need_cfg"])
            if s["pending"] > 0:
                s["pending"] -= 1; ok = False
            s["last"] = int(ok)
    def _obs(self):
        s = self.state
        return [s["fixed"], s["cfg"], s["dep"], s["pending"], s["last"], s["runs"]]


class ResourceEnv(Env):
    family = "resource_management"
    def _params(self, rng): return dict(cap=rng.choice([3, 4, 5]), expand_cost=rng.choice([1, 2]), reserved=rng.choice([0, 1]))
    def _init_actions(self, ops): super()._init_actions(["alloc1", "alloc2", "alloc3", "free1", "expand", "reset"])
    def __init__(self, family, idx, seed):
        super().__init__(family, idx, seed); self._init_actions(None)
    def _initial(self):
        return dict(cap=self.params["cap"], used=0, reserved=self.params["reserved"], expanded=0)
    def _step(self, op):
        s = self.state; p = self.params
        if op.startswith("alloc"):
            a = int(op[-1])
            if s["used"] + a <= s["cap"] - s["reserved"]:
                s["used"] += a
        elif op == "free1":
            s["used"] = max(0, s["used"] - 1)
        elif op == "expand":
            s["cap"] += 2; s["expanded"] += 1
            s["reserved"] = min(2, s["reserved"] + (p["expand_cost"] - 1))
        elif op == "reset":
            s.update(used=0, reserved=p["reserved"], expanded=0)
    def _obs(self):
        s = self.state
        return [s["cap"], s["used"], s["reserved"], s["cap"] - s["used"] - s["reserved"], s["expanded"]]


class DistributedEnv(Env):
    family = "distributed_workflows"
    def _params(self, rng): return dict(delay=rng.choice([1, 2, 3]), fail_every=rng.choice([0, 3, 4]))
    def _init_actions(self, ops): super()._init_actions(["enqueue", "process", "stop_worker", "start_worker", "retry"])
    def __init__(self, family, idx, seed):
        super().__init__(family, idx, seed); self._init_actions(None)
    def _initial(self):
        return dict(q=0, done=0, cd=0, worker=True, attempts=0, failed=0)
    def _step(self, op):
        s = self.state; p = self.params
        if op == "enqueue":
            s["q"] += 1; s["cd"] += p["delay"]
        elif op == "process":
            if not s["worker"] or s["q"] <= 0: return
            if s["cd"] > 0:
                s["cd"] -= 1
            else:
                s["attempts"] += 1
                if p["fail_every"] and s["attempts"] % p["fail_every"] == 0:
                    s["failed"] += 1
                else:
                    s["q"] -= 1; s["done"] += 1
        elif op == "stop_worker": s["worker"] = False
        elif op == "start_worker": s["worker"] = True
        elif op == "retry":
            if s["failed"] > 0:
                s["failed"] -= 1; s["q"] += 1
    def _obs(self):
        s = self.state
        return [s["q"], s["done"], s["worker"], s["failed"], s["attempts"] % 5]


FAMILIES = ["unknown_state_machine", "filesystem", "databases", "software_systems", "resource_management", "distributed_workflows"]
CLASSES = {"unknown_state_machine": StateMachine, "filesystem": FileSystemEnv, "databases": DatabaseEnv,
           "software_systems": SoftwareEnv, "resource_management": ResourceEnv, "distributed_workflows": DistributedEnv}


def make_manifest():
    out = []
    for fi, fam in enumerate(FAMILIES):
        for j in range(6):
            seed = 20261214 + fi * 100 + j * 17
            split = "development" if j < 3 else "sealed"
            out.append(dict(id=f"{fam}-{j}", family=fam, index=j, seed=seed, split=split))
    return out


def make_env(case):
    return CLASSES[case["family"]](case["family"], case["index"], case["seed"])


def replay(env, actions):
    env.state = env._initial()
    out = [env.observe()]; steps = []
    for a in actions:
        obs, _, done = env.step(a)
        steps.append(dict(action=a, obs=list(obs))); out.append(list(obs))
    return out, steps

if __name__ == "__main__":
    m = make_manifest(); print(len(m), m[:3]);
    for c in m[:6]:
        e=make_env(c); print(c['id'], e.actions(), e.observe())
