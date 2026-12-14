"""Six independent executable world families for REALITY-QUAL.

Each world has its own ground-truth transition implementation in Python.  The
SafeDecisions models are supplied as explicitly declared Graph IR; where marked
"partial", one real mechanism is deliberately omitted so the gap between a
declared model and environmental truth can be measured without pretending the
engine learned the model.

No class here imports SafeDecisions.
"""
import copy, json, math, os, random, shutil, sqlite3, subprocess, tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


class World:
    family = "base"
    exact_actions = []
    partial_actions = []
    def initial(self): raise NotImplementedError
    def spec(self, mode): raise NotImplementedError
    def labels(self): raise NotImplementedError
    def step(self, state, label): raise NotImplementedError
    def observe(self, state): return list(state)
    def try_step(self, state, label):
        try:
            return self.step(state, label), True
        except Rejected:
            return None, False


class Rejected(Exception):
    pass


def _wr(vals):
    return list(vals)


# ------------------------------------------------------------------ filesystem
class FSWorld(World):
    family = "filesystem"
    names = ["f0", "f1"]
    def initial(self):
        return [False, False, 0, 0, False, False, 0, 0]
    def labels(self):
        return [f"write({f},{n})" for f in self.names for n in (1, 2)] + \
               [f"chmod_ro({f})" for f in self.names] + [f"chmod_rw({f})" for f in self.names] + \
               [f"delete({f})" for f in self.names]
    def _unpack(self, s):
        return dict(ex=list(s[0:2]), size=list(s[2:4]), wr=list(s[4:6]))
    def _pack(self, d):
        return d["ex"] + d["size"] + d["wr"] + [sum(d["size"]), sum(1 for e, w in zip(d["ex"], d["wr"]) if e and not w)]
    def step(self, s, label):
        d = self._unpack(s)
        name, rest = label.split("("); args = rest[:-1].split(",")
        i = self.names.index(args[0])
        if name == "write":
            n = int(args[1])
            if d["ex"][i] and not d["wr"][i]:
                raise Rejected("EACCES: read-only file")
            if d["ex"][i]:
                d["size"][i] += n
            else:
                d["ex"][i] = True; d["size"][i] = n; d["wr"][i] = True
        elif name in ("chmod_ro", "chmod_rw"):
            if not d["ex"][i]: raise Rejected("ENOENT")
            d["wr"][i] = (name == "chmod_rw")
        elif name == "delete":
            if not d["ex"][i]: raise Rejected("ENOENT")
            d["ex"][i] = False; d["size"][i] = 0; d["wr"][i] = False
        else: raise ValueError(label)
        return self._pack(d)
    def reward(self, s):
        return sum(s[2:4])
    def terminated(self, s): return False
    def invariants(self, s):
        return [sum(s[2:4]) >= 0]
    def spec(self, mode="exact"):
        names = self.names
        write_pre = ["!exists(?f) || writable(?f)"] if mode == "exact" else []
        return {
            "name": "rq_fs", "version": 1, "types": {"File": names},
            "variables": [
                {"name": "exists", "kind": "state", "type": "bool", "entity": "File", "default": False},
                {"name": "size", "kind": "state", "type": "int", "entity": "File", "default": 0, "min": 0},
                {"name": "writable", "kind": "state", "type": "bool", "entity": "File", "default": False},
                {"name": "total_size", "kind": "derived", "type": "int", "default": 0},
                {"name": "ro_count", "kind": "derived", "type": "int", "default": 0},
            ],
            "rules": [
                {"target": "total_size", "expr": "sum(?f in File, size(?f))"},
                {"target": "ro_count", "expr": "count(?f in File, exists(?f) && !writable(?f))"},
            ],
            "actions": [
                {"name": "write", "params": [{"name": "f", "type": "File"}, {"name": "n", "type": "int", "min": 1, "max": 2}],
                 "pre": write_pre, "effects": [
                     {"target": "exists", "index": "?f", "value": "true"},
                     {"target": "size", "index": "?f", "value": "if exists(?f) then size(?f) + ?n else ?n"},
                     {"target": "writable", "index": "?f", "value": "if exists(?f) then writable(?f) else true"}]},
                {"name": "chmod_ro", "params": [{"name": "f", "type": "File"}], "pre": ["exists(?f)"],
                 "effects": [{"target": "writable", "index": "?f", "value": "false"}]},
                {"name": "chmod_rw", "params": [{"name": "f", "type": "File"}], "pre": ["exists(?f)"],
                 "effects": [{"target": "writable", "index": "?f", "value": "true"}]},
                {"name": "delete", "params": [{"name": "f", "type": "File"}], "pre": ["exists(?f)"],
                 "effects": [{"target": "exists", "index": "?f", "value": "false"},
                             {"target": "size", "index": "?f", "value": "0"},
                             {"target": "writable", "index": "?f", "value": "false"}]},
            ],
            "invariants": ["total_size >= 0"], "reward": "total_size",
        }
    partial_gap = "write omits writable precondition"


# ------------------------------------------------------------------------ git
class GitWorld(World):
    family = "git_repository"
    def initial(self):
        return [True, False, False, 0, 0, False, 0, False]
    def labels(self):
        return ["create_topic", "checkout_topic", "checkout_main", "edit", "commit", "merge", "discard"]
    def step(self, s, label):
        on_main, on_topic, has_topic, cm, ct, dirty, total, ahead = s
        if label == "edit":
            dirty = True
        elif label == "commit":
            if not dirty: raise Rejected("nothing to commit")
            if on_main: cm += 1
            elif on_topic: ct += 1
            else: raise Rejected("detached")
            dirty = False
        elif label == "create_topic":
            if has_topic: raise Rejected("branch exists")
            has_topic = True
        elif label == "checkout_topic":
            if not has_topic or dirty or on_topic: raise Rejected("checkout blocked")
            on_topic, on_main = True, False
        elif label == "checkout_main":
            if dirty or on_main: raise Rejected("checkout blocked")
            on_main, on_topic = True, False
        elif label == "merge":
            if not on_main or not has_topic or dirty: raise Rejected("merge blocked")
            cm += ct; ct = 0
        elif label == "discard":
            if not dirty: raise Rejected("clean")
            dirty = False
        else: raise ValueError(label)
        return [on_main, on_topic, has_topic, cm, ct, dirty, cm + ct, has_topic and ct > 0]
    def reward(self, s): return s[6]
    def terminated(self, s): return False
    def invariants(self, s): return [not (s[0] and s[1])]
    def spec(self, mode="exact"):
        if mode == "exact":
            pre_checkout_topic = ["has_topic && !dirty && !on_topic"]
            pre_checkout_main = ["!dirty && !on_main"]
            pre_merge = ["on_main && has_topic && !dirty"]
        else:
            pre_checkout_topic = ["has_topic && !on_topic"]
            pre_checkout_main = ["!on_main"]
            pre_merge = ["on_main && has_topic"]
        return {
            "name": "rq_git", "version": 1,
            "variables": [
                {"name": "on_main", "kind": "state", "type": "bool", "default": True},
                {"name": "on_topic", "kind": "state", "type": "bool", "default": False},
                {"name": "has_topic", "kind": "state", "type": "bool", "default": False},
                {"name": "commits_main", "kind": "state", "type": "int", "default": 0, "min": 0},
                {"name": "commits_topic", "kind": "state", "type": "int", "default": 0, "min": 0},
                {"name": "dirty", "kind": "state", "type": "bool", "default": False},
                {"name": "total_commits", "kind": "derived", "type": "int", "default": 0},
                {"name": "ahead", "kind": "derived", "type": "bool", "default": False},
            ],
            "rules": [
                {"target": "total_commits", "expr": "commits_main + commits_topic"},
                {"target": "ahead", "expr": "has_topic && commits_topic > 0"},
            ],
            "actions": [
                {"name": "edit", "effects": [{"target": "dirty", "value": "true"}]},
                {"name": "commit", "pre": ["dirty"], "effects": [
                    {"target": "dirty", "value": "false"},
                    {"target": "commits_main", "value": "if on_main then commits_main + 1 else commits_main"},
                    {"target": "commits_topic", "value": "if on_topic then commits_topic + 1 else commits_topic"}]},
                {"name": "create_topic", "pre": ["!has_topic"], "effects": [{"target": "has_topic", "value": "true"}]},
                {"name": "checkout_topic", "pre": pre_checkout_topic, "effects": [
                    {"target": "on_topic", "value": "true"}, {"target": "on_main", "value": "false"}]},
                {"name": "checkout_main", "pre": pre_checkout_main, "effects": [
                    {"target": "on_main", "value": "true"}, {"target": "on_topic", "value": "false"}]},
                {"name": "merge", "pre": pre_merge, "effects": [
                    {"target": "commits_main", "value": "commits_main + commits_topic"},
                    {"target": "commits_topic", "value": "0"}]},
                {"name": "discard", "pre": ["dirty"], "effects": [{"target": "dirty", "value": "false"}]},
            ],
            "invariants": ["!(on_main && on_topic)"], "reward": "total_commits",
        }
    partial_gap = "checkout/merge omit dirty precondition"


# --------------------------------------------------------------------- sqlite
class SQLiteWorld(World):
    family = "sqlite_database"
    names = ["i0", "i1", "i2"]
    def initial(self):
        return [False, False, False, 0, 0, 0, True, 0, 0]
    def labels(self):
        return [f"add({x},{q})" for x in self.names for q in range(0, 4)] + \
               [f"set_qty({x},{q})" for x in self.names for q in range(0, 4)] + \
               [f"remove({x})" for x in self.names] + ["drop_user", "add_user"]
    def _unpack(self, s):
        return dict(ex=list(s[0:3]), qty=list(s[3:6]), user=s[6])
    def _pack(self, d):
        return d["ex"] + d["qty"] + [d["user"], sum(1 for x in d["ex"] if x), sum(d["qty"])]
    def step(self, s, label):
        d = self._unpack(s)
        if label == "drop_user":
            if not d["user"]: raise Rejected("user already inactive")
            d["user"] = False
        elif label == "add_user":
            if d["user"]: raise Rejected("user already active")
            d["user"] = True
        else:
            name, rest = label.split("("); args = rest[:-1].split(",")
            i = self.names.index(args[0]); q = int(args[1]) if len(args) > 1 else 0
            if name == "add":
                if d["ex"][i]: raise Rejected("UNIQUE constraint failed")
                if not d["user"]: raise Rejected("FOREIGN KEY / trigger failed")
                d["ex"][i] = True; d["qty"][i] = q
            elif name == "set_qty":
                if not d["ex"][i]: raise Rejected("no such row")
                d["qty"][i] = q
            elif name == "remove":
                if not d["ex"][i]: raise Rejected("no such row")
                d["ex"][i] = False; d["qty"][i] = 0
            else: raise ValueError(label)
        return self._pack(d)
    def reward(self, s): return s[8]
    def terminated(self, s): return False
    def invariants(self, s): return [all(q >= 0 for q in s[3:6])]
    def spec(self, mode="exact"):
        add_pre = ["!exists(?i) && user_ok"] if mode == "exact" else ["!exists(?i)"]
        return {
            "name": "rq_sqlite", "version": 1, "types": {"Item": self.names},
            "variables": [
                {"name": "exists", "kind": "state", "type": "bool", "entity": "Item", "default": False},
                {"name": "qty", "kind": "state", "type": "int", "entity": "Item", "default": 0, "min": 0, "max": 10},
                {"name": "user_ok", "kind": "state", "type": "bool", "default": True},
                {"name": "row_count", "kind": "derived", "type": "int", "default": 0},
                {"name": "total_qty", "kind": "derived", "type": "int", "default": 0},
            ],
            "rules": [
                {"target": "row_count", "expr": "count(?i in Item, exists(?i))"},
                {"target": "total_qty", "expr": "sum(?i in Item, qty(?i))"},
            ],
            "actions": [
                {"name": "add", "params": [{"name": "i", "type": "Item"}, {"name": "q", "type": "int", "min": 0, "max": 3}],
                 "pre": add_pre, "effects": [
                     {"target": "exists", "index": "?i", "value": "true"},
                     {"target": "qty", "index": "?i", "value": "?q"}]},
                {"name": "set_qty", "params": [{"name": "i", "type": "Item"}, {"name": "q", "type": "int", "min": 0, "max": 3}],
                 "pre": ["exists(?i)"], "effects": [{"target": "qty", "index": "?i", "value": "?q"}]},
                {"name": "remove", "params": [{"name": "i", "type": "Item"}], "pre": ["exists(?i)"],
                 "effects": [{"target": "exists", "index": "?i", "value": "false"},
                             {"target": "qty", "index": "?i", "value": "0"}]},
                {"name": "drop_user", "pre": ["user_ok"], "effects": [{"target": "user_ok", "value": "false"}]},
                {"name": "add_user", "pre": ["!user_ok"], "effects": [{"target": "user_ok", "value": "true"}]},
            ],
            "invariants": ["total_qty >= 0"], "reward": "total_qty",
        }
    partial_gap = "add omits active-user/trigger precondition (FK/trigger hidden)"


# ------------------------------------------------------------------ software
class SWEWorld(World):
    family = "software_python"
    def initial(self):
        return [False, False, False, False, 0, False]
    def labels(self):
        return ["patch", "configure", "install_dep", "run_tests"]
    def step(self, s, label):
        fixed, configured, dep, last, runs, ready = s
        if label == "patch":
            if fixed: raise Rejected("already fixed")
            fixed = True
        elif label == "configure":
            if configured: raise Rejected("already configured")
            configured = True
        elif label == "install_dep":
            if dep: raise Rejected("already installed")
            dep = True
        elif label == "run_tests":
            runs += 1
            last = fixed and configured and dep
        else: raise ValueError(label)
        return [fixed, configured, dep, last, runs, fixed and configured and dep]
    def reward(self, s): return 1.0 if s[3] else 0.0
    def terminated(self, s): return False
    def invariants(self, s): return [s[4] >= 0]
    def spec(self, mode="exact"):
        last_expr = "fixed && configured && dep_ok" if mode == "exact" else "fixed && dep_ok"
        ready_expr = "fixed && configured && dep_ok"
        return {
            "name": "rq_swe", "version": 1,
            "variables": [
                {"name": "fixed", "kind": "state", "type": "bool", "default": False},
                {"name": "configured", "kind": "state", "type": "bool", "default": False},
                {"name": "dep_ok", "kind": "state", "type": "bool", "default": False},
                {"name": "last_pass", "kind": "state", "type": "bool", "default": False},
                {"name": "runs", "kind": "state", "type": "int", "default": 0, "min": 0},
                {"name": "ready", "kind": "derived", "type": "bool", "default": False},
            ],
            "rules": [{"target": "ready", "expr": ready_expr}],
            "actions": [
                {"name": "patch", "pre": ["!fixed"], "effects": [{"target": "fixed", "value": "true"}]},
                {"name": "configure", "pre": ["!configured"], "effects": [{"target": "configured", "value": "true"}]},
                {"name": "install_dep", "pre": ["!dep_ok"], "effects": [{"target": "dep_ok", "value": "true"}]},
                {"name": "run_tests", "effects": [
                    {"target": "runs", "value": "runs + 1"},
                    {"target": "last_pass", "value": last_expr}]},
            ],
            "invariants": ["runs >= 0"], "reward": "if last_pass then 1.0 else 0.0",
        }
    partial_gap = "run_tests omits configured dependency from predicted pass"


# ------------------------------------------------------------- infrastructure
class InfraWorld(World):
    family = "infrastructure"
    def initial(self):
        return [True, False, 1, 1, False, 2]
    def labels(self):
        return ["start_db", "stop_db", "start_api", "stop_api"] + \
               [f"scale({n})" for n in range(0, 4)] + [f"set_load({n})" for n in range(0, 5)]
    def step(self, s, label):
        db, api, rep, load, healthy, cap = s
        if label == "start_db":
            if db: raise Rejected("db already up")
            db = True
        elif label == "stop_db":
            if not db: raise Rejected("db already down")
            db = False
        elif label == "start_api":
            if api or not db: raise Rejected("api cannot start")
            api = True
        elif label == "stop_api":
            if not api: raise Rejected("api already down")
            api = False
        elif label.startswith("scale("):
            rep = int(label[6:-1])
        elif label.startswith("set_load("):
            load = int(label[9:-1])
        else: raise ValueError(label)
        cap = 2 * rep
        return [db, api, rep, load, api and db and load <= cap, cap]
    def reward(self, s): return 1.0 if s[4] else 0.0
    def terminated(self, s): return False
    def invariants(self, s): return [s[3] >= 0]
    def spec(self, mode="exact"):
        start_api_pre = ["!api_up && db_up"] if mode == "exact" else ["!api_up"]
        return {
            "name": "rq_infra", "version": 1,
            "variables": [
                {"name": "db_up", "kind": "state", "type": "bool", "default": True},
                {"name": "api_up", "kind": "state", "type": "bool", "default": False},
                {"name": "replicas", "kind": "state", "type": "int", "default": 1, "min": 0, "max": 10},
                {"name": "load", "kind": "state", "type": "int", "default": 1, "min": 0, "max": 20},
                {"name": "healthy", "kind": "derived", "type": "bool", "default": False},
                {"name": "capacity", "kind": "derived", "type": "int", "default": 0},
            ],
            "rules": [
                {"target": "healthy", "expr": "api_up && db_up && load <= 2 * replicas"},
                {"target": "capacity", "expr": "2 * replicas"},
            ],
            "actions": [
                {"name": "start_db", "pre": ["!db_up"], "effects": [{"target": "db_up", "value": "true"}]},
                {"name": "stop_db", "pre": ["db_up"], "effects": [{"target": "db_up", "value": "false"}]},
                {"name": "start_api", "pre": start_api_pre, "effects": [{"target": "api_up", "value": "true"}]},
                {"name": "stop_api", "pre": ["api_up"], "effects": [{"target": "api_up", "value": "false"}]},
                {"name": "scale", "params": [{"name": "n", "type": "int", "min": 0, "max": 3}],
                 "effects": [{"target": "replicas", "value": "?n"}]},
                {"name": "set_load", "params": [{"name": "n", "type": "int", "min": 0, "max": 4}],
                 "effects": [{"target": "load", "value": "?n"}]},
            ],
            "invariants": ["load >= 0"], "reward": "if healthy then 1.0 else 0.0",
        }
    partial_gap = "start_api omits db_up dependency precondition"


# ---------------------------------------------------------------- distributed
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


WORLDS = [FSWorld(), GitWorld(), SQLiteWorld(), SWEWorld(), InfraWorld(), DistributedWorld()]


def generate_schedule(world, n, seed):
    rng = random.Random(seed)
    state = world.initial()
    labels = world.labels()
    sched = []
    # Weight labels by whether they currently produce a change, but do not hide
    # any surface action from the model. At least one action is always valid.
    for _ in range(n):
        options = []
        for lab in labels:
            ns, ok = world.try_step(state, lab)
            if ok:
                options.append((lab, ns))
        if not options:
            break
        # Avoid long drifting only toward one action; sample uniformly.
        lab, state = rng.choice(options)
        sched.append(lab)
    return sched


def make_schedule_from(world, state0, n, seed, avoid_stuck=True):
    rng = random.Random(seed)
    state = list(state0)
    labels = world.labels()
    out = []
    for _ in range(n):
        opts = []
        for lab in labels:
            ns, ok = world.try_step(state, lab)
            if not ok:
                continue
            if avoid_stuck and ns == state:
                continue
            opts.append((lab, ns))
        if not opts:
            for lab in labels:
                ns, ok = world.try_step(state, lab)
                if ok:
                    opts.append((lab, ns))
        if not opts:
            break
        lab, state = rng.choice(opts)
        out.append(lab)
    return out


def make_schedule(world, n, seed, avoid_stuck=True):
    """Generate a truth-valid action sequence with enough state churn."""
    return make_schedule_from(world, world.initial(), n, seed, avoid_stuck)


def _replay_allow_reject(world, schedule):
    state = world.initial()
    rows = []
    for i, lab in enumerate(schedule):
        ns, ok = world.try_step(state, lab)
        if not ok:
            ns = list(state)
        rows.append(dict(t=i + 1, action=lab, state=list(ns), reward=world.reward(ns),
                         terminated=world.terminated(ns), invariants=world.invariants(ns),
                         accepted=ok))
        state = ns
    return rows


# Minimal triggers for each omitted mechanism. Rejected truth actions are no-ops.
TRIGGERS = {
    "filesystem": ["write(f0,1)", "chmod_ro(f0)", "write(f0,1)"],
    "git_repository": ["create_topic", "checkout_topic", "edit", "checkout_main"],
    "sqlite_database": ["drop_user", "add(i0,1)"],
    "software_python": ["patch", "install_dep", "run_tests"],
    "infrastructure": ["stop_db", "start_api"],
    "distributed_workflow": ["enqueue", "process", "process"],
}


def partial_schedule(world, horizon, seed):
    motif = TRIGGERS.get(world.family, [])
    if horizon <= len(motif):
        return motif[:horizon]
    rows = _replay_allow_reject(world, motif)
    state = rows[-1]["state"] if rows else world.initial()
    rest = make_schedule_from(world, state, horizon - len(motif), seed + 1)
    return motif + rest


def replay(world, schedule, allow_reject=True):
    if allow_reject:
        return _replay_allow_reject(world, schedule)
    state = world.initial()
    rows = []
    for i, lab in enumerate(schedule):
        ns = world.step(state, lab)
        rows.append(dict(t=i + 1, action=lab, state=ns, reward=world.reward(ns),
                         terminated=world.terminated(ns), invariants=world.invariants(ns),
                         accepted=True))
        state = ns
    return rows


def check_world(world, row, got):
    """Compare one independent world observation with one simulator step."""
    bad = []
    if list(got["state"]) != list(row["state"]):
        # allow numeric equality for ints/reals only when exact values agree
        if len(got["state"]) != len(row["state"]) or any(
            (type(a) is bool) != (type(b) is bool) or (not isinstance(a, bool) and a != b)
            for a, b in zip(got["state"], row["state"])):
            bad.append("state")
    if not (isinstance(got.get("reward"), (int, float)) and abs(float(got["reward"]) - float(row["reward"])) <= 1e-12):
        bad.append("reward")
    if got.get("terminated") != row["terminated"]:
        bad.append("terminated")
    gi = got.get("invariants", [])
    if len(gi) != len(row["invariants"]) or any(bool(v) != bool(e) for (_, v), e in zip(gi, row["invariants"])):
        bad.append("invariants")
    return bad


if __name__ == "__main__":
    for w in WORLDS:
        s = w.spec("exact")
        p = w.spec("partial")
        print(w.family, len(w.labels()), len(s["variables"]), len(w.make_schedule(10, 1)) if hasattr(w, 'make_schedule') else '')
        assert s != p
