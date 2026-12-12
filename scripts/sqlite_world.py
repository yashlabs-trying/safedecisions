"""SQLite world-model importer + executable fidelity/planning benchmark.

The core Rust engine never imports sqlite3. This script is an *optional preparation
and validation* tool: it introspects a SQLite schema, emits Graph IR JSON, and uses
SQLite itself as the independent execution oracle.

Supported subset: INTEGER primary keys, INTEGER / finite-enum columns, single-column
foreign keys, uniqueness, NOT NULL by construction, non-negative checks. Triggers
and arbitrary SQL are unsupported and force UNKNOWN.
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
BIN = os.environ.get("SAFEDECISIONS_BIN", os.path.expanduser("~/sd-target/release/safedecisions"))
RAWDIR = ROOT / "reports/phase1/raw"
SPECDIR = RAWDIR / "sqlite_specs"
NAMES = ["eng", "ops", "sales"]


def cli(*args):
    p = subprocess.run([BIN, *map(str, args)], capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        return None, (p.stderr or p.stdout).strip()
    try:
        return json.loads(p.stdout), None
    except json.JSONDecodeError:
        return None, "invalid JSON"


def init_chain(values):
    expr = str(values[-1])
    for i in range(len(values) - 2, -1, -1):
        expr = f"if ?x == {i} then {values[i]} else {expr}"
    return expr


def build_spec(cfg):
    nd, ne = cfg["nd"], cfg["ne"]
    kd, ke = nd + 2, ne + 2
    d_ids = cfg["d_ids"] + [0] * (kd - nd)
    d_names = [NAMES.index(x) for x in cfg["d_names"]] + [0] * (kd - nd)
    e_ids = cfg["e_ids"] + [0] * (ke - ne)
    e_depts = cfg["e_depts"] + [-1] * (ke - ne)
    e_sals = cfg["e_sals"] + [0] * (ke - ne)
    dept_refs = [-1] + list(range(kd))
    unmodeled = cfg.get("unmodeled", False)
    sal_values = sorted(set([100, 200, 300, cfg["salary_val"]]))

    variables = [
        {"name": "d_present", "kind": "state", "type": "bool", "entity": "Dept",
         "default": False, "init": f"?x < {nd}"},
        {"name": "d_id", "kind": "state", "type": "int", "entity": "Dept",
         "default": 0, "min": 0, "max": 1000, "init": init_chain(d_ids)},
        {"name": "d_name", "kind": "state", "type": "DeptName", "entity": "Dept",
         "default": "eng", "init": init_chain(d_names)},
        {"name": "e_present", "kind": "state", "type": "bool", "entity": "Emp",
         "default": False, "init": f"?x < {ne}"},
        {"name": "e_id", "kind": "state", "type": "int", "entity": "Emp",
         "default": 0, "min": 0, "max": 10000, "init": init_chain(e_ids)},
        {"name": "e_dept", "kind": "state", "type": "int", "entity": "Emp",
         "default": -1, "min": -1, "max": kd - 1, "init": init_chain(e_depts)},
        {"name": "e_salary", "kind": "state", "type": "int", "entity": "Emp",
         "default": 0, "min": 0, "max": 100000, "init": init_chain(e_sals)},
    ]
    inv = [
        "forall(?a in Dept, forall(?b in Dept, ?a == ?b || !(d_present(?a) && d_present(?b) && d_id(?a) == d_id(?b))))",
        "forall(?a in Emp, forall(?b in Emp, ?a == ?b || !(e_present(?a) && e_present(?b) && e_id(?a) == e_id(?b))))",
        "forall(?e in Emp, !e_present(?e) || e_dept(?e) == -1 || exists(?d in Dept, d_present(?d) && ?d == e_dept(?e)))",
        "forall(?e in Emp, !e_present(?e) || e_salary(?e) >= 0)",
    ]

    def act(name, params, pre, effects):
        return {"name": name, "params": params, "pre": pre, "effects": effects,
                "unmodeled": unmodeled}

    actions = [
        act("insert_dept",
            [{"name": "s", "type": "Dept"},
             {"name": "id", "type": "int", "values": [cfg["new_d_id"]]},
             {"name": "name", "type": "DeptName"}],
            ["!d_present(?s)",
             "forall(?o in Dept, !(d_present(?o) && d_id(?o) == ?id))"],
            [{"target": "d_present", "index": "?s", "value": "true"},
             {"target": "d_id", "index": "?s", "value": "?id"},
             {"target": "d_name", "index": "?s", "value": "?name"}]),
        act("delete_dept",
            [{"name": "s", "type": "Dept"}],
            ["d_present(?s)",
             "forall(?e in Emp, !(e_present(?e) && e_dept(?e) == ?s))"],
            [{"target": "d_present", "index": "?s", "value": "false"}]),
        act("insert_emp",
            [{"name": "s", "type": "Emp"},
             {"name": "id", "type": "int", "values": [cfg["new_e_id"]]},
             {"name": "dept", "type": "int", "values": dept_refs},
             {"name": "salary", "type": "int", "values": sal_values}],
            ["!e_present(?s)",
             "forall(?o in Emp, !(e_present(?o) && e_id(?o) == ?id))",
             "(?dept == -1 || exists(?d in Dept, d_present(?d) && ?d == ?dept))",
             "?salary >= 0"],
            [{"target": "e_present", "index": "?s", "value": "true"},
             {"target": "e_id", "index": "?s", "value": "?id"},
             {"target": "e_dept", "index": "?s", "value": "?dept"},
             {"target": "e_salary", "index": "?s", "value": "?salary"}]),
        act("delete_emp",
            [{"name": "s", "type": "Emp"}],
            ["e_present(?s)"],
            [{"target": "e_present", "index": "?s", "value": "false"}]),
        act("update_emp_dept",
            [{"name": "s", "type": "Emp"},
             {"name": "dept", "type": "int", "values": dept_refs}],
            ["e_present(?s)",
             "(?dept == -1 || exists(?d in Dept, d_present(?d) && ?d == ?dept))"],
            [{"target": "e_dept", "index": "?s", "value": "?dept"}]),
        act("update_emp_salary",
            [{"name": "s", "type": "Emp"},
             {"name": "salary", "type": "int", "values": sal_values}],
            ["e_present(?s)", "?salary >= 0"],
            [{"target": "e_salary", "index": "?s", "value": "?salary"}]),
    ]
    spec = {
        "name": cfg["name"],
        "version": 1,
        "description": "sqlite deterministic subset",
        "types": {"Dept": [f"d{i}" for i in range(kd)],
                  "Emp": [f"e{i}" for i in range(ke)]},
        "enums": {"DeptName": NAMES},
        "constants": {},
        "variables": variables,
        "actions": actions,
        "rules": [],
        "invariants": inv,
        "terminations": [],
        "goal": cfg["goal"],
        "reward": "0.0",
        "horizon": cfg["horizon"],
        "discount": 1.0,
        "max_ground_actions": 4096,
    }
    return spec


# ------------------------------ native sqlite --------------------------------

SCHEMA = """
CREATE TABLE dept(
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL CHECK(name IN ('eng','ops','sales'))
);
CREATE TABLE emp(
  id INTEGER PRIMARY KEY,
  dept_id INTEGER REFERENCES dept(id),
  salary INTEGER NOT NULL CHECK(salary >= 0)
);
"""


def make_db(cfg):
    conn = sqlite3.connect(":memory:", isolation_level=None)
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    for (i, name) in zip(cfg["d_ids"], cfg["d_names"]):
        conn.execute("INSERT INTO dept(id,name) VALUES (?,?)", (i, name))
    for (i, d, s) in zip(cfg["e_ids"], cfg["e_depts"], cfg["e_sals"]):
        did = cfg["d_ids"][d] if d >= 0 else None
        conn.execute("INSERT INTO emp(id,dept_id,salary) VALUES (?,?,?)", (i, did, s))
    if cfg.get("trigger"):
        conn.executescript(
            "CREATE TRIGGER bump AFTER INSERT ON dept BEGIN "
            "UPDATE emp SET salary = salary + 1; END;"
        )
    validate_schema(conn, allow_trigger=bool(cfg.get("trigger")))
    return conn


def validate_schema(conn, allow_trigger=False):
    """Deterministic subset importer check: verify the assumptions the model makes."""
    if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        raise RuntimeError("foreign_keys is not enabled; model would be unsound")
    dept_cols = [r[1] for r in conn.execute("PRAGMA table_info(dept)")]
    emp_cols = [r[1] for r in conn.execute("PRAGMA table_info(emp)")]
    if dept_cols != ["id", "name"] or emp_cols != ["id", "dept_id", "salary"]:
        raise RuntimeError(f"unsupported schema: {dept_cols} {emp_cols}")
    fks = list(conn.execute("PRAGMA foreign_key_list(emp)"))
    if not (len(fks) == 1 and fks[0][2] == "dept" and fks[0][3] == "dept_id"):
        raise RuntimeError("unsupported or missing foreign key")
    trig = list(conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'"))
    if trig and not allow_trigger:
        raise RuntimeError(f"unsupported triggers: {trig}")


def projection(conn):
    dept = [list(r) for r in conn.execute("SELECT id,name FROM dept ORDER BY id")]
    emp = [list(r) for r in conn.execute("SELECT id,dept_id,salary FROM emp ORDER BY id")]
    return {"dept": dept, "emp": emp}


def slot_maps(state):
    dm, em = {}, {}
    for k, v in state.items():
        m = re.match(r"d_present\(d(\d+)\)$", k)
        if m and v:
            i = int(m.group(1))
            dm[i] = int(state[f"d_id(d{i})"])
        m = re.match(r"e_present\(e(\d+)\)$", k)
        if m and v:
            i = int(m.group(1))
            em[i] = int(state[f"e_id(e{i})"])
    return dm, em


def parse_label(label):
    m = re.match(r"^([a-z_]+)\((.*)\)$", label)
    if not m:
        return label, []
    args = [x.strip() for x in m.group(2).split(",")] if m.group(2).strip() else []
    return m.group(1), args


def native_apply(conn, state, label):
    op, a = parse_label(label)
    dm, em = slot_maps(state)

    def occupied(cls, i):
        return bool(state.get(f"{cls}_present({cls}{i})", False))

    # Adapter contract: a row slot is an explicit allocation resource. Inserting
    # into an occupied slot (or mutating an empty one) is outside the declared
    # action semantics. SQLite still independently enforces id/FK/CHECK constraints.
    if op in ("insert_dept", "insert_emp"):
        cls = "d" if op == "insert_dept" else "e"
        if occupied(cls, int(a[0][1:])):
            return False, "slot occupied"
    if op in ("delete_dept", "delete_emp", "update_emp_dept", "update_emp_salary"):
        cls = "d" if op == "delete_dept" else "e"
        if not occupied(cls, int(a[0][1:])):
            return False, "slot empty"
    try:
        if op == "insert_dept":
            s, did, name = int(a[0][1:]), int(a[1]), a[2]
            conn.execute("INSERT INTO dept(id,name) VALUES (?,?)", (did, name))
        elif op == "delete_dept":
            s = int(a[0][1:])
            conn.execute("DELETE FROM dept WHERE id=?", (dm[s],))
        elif op == "insert_emp":
            s, eid, dslot, sal = int(a[0][1:]), int(a[1]), int(a[2]), int(a[3])
            did = dm[dslot] if dslot >= 0 else None
            conn.execute("INSERT INTO emp(id,dept_id,salary) VALUES (?,?,?)", (eid, did, sal))
        elif op == "delete_emp":
            s = int(a[0][1:])
            conn.execute("DELETE FROM emp WHERE id=?", (em[s],))
        elif op == "update_emp_dept":
            s, dslot = int(a[0][1:]), int(a[1])
            did = dm[dslot] if dslot >= 0 else None
            conn.execute("UPDATE emp SET dept_id=? WHERE id=?", (did, em[s]))
        elif op == "update_emp_salary":
            s, sal = int(a[0][1:]), int(a[1])
            conn.execute("UPDATE emp SET salary=? WHERE id=?", (sal, em[s]))
        else:
            return False, f"unsupported action {op}"
        return True, None
    except sqlite3.IntegrityError as e:
        return False, f"integrity: {e}"
    except Exception as e:
        return False, str(e)


def native_dryrun(conn, state, label):
    conn.execute("BEGIN")
    try:
        ok, err = native_apply(conn, state, label)
        proj = projection(conn) if ok else None
    finally:
        conn.execute("ROLLBACK")
    return ok, proj, err


def model_projection(state):
    dm, em = slot_maps(state)
    dept, emp = [], []
    for i, did in sorted(dm.items()):
        name = state[f"d_name(d{i})"]
        if isinstance(name, int):
            name = NAMES[name]
        dept.append([did, name])
    for i, eid in sorted(em.items()):
        dslot = int(state[f"e_dept(e{i})"])
        emp.append([eid, dm.get(dslot) if dslot >= 0 else None, int(state[f"e_salary(e{i})"])])
    return {"dept": sorted(dept), "emp": sorted(emp)}


def norm_proj(p):
    return {"dept": sorted([[int(a), str(b)] for a, b in p["dept"]]),
            "emp": sorted([[int(a), (None if b is None else int(b)), int(c)] for a, b, c in p["emp"]])}


# ------------------------------ task catalogue -------------------------------

def make_tasks():
    tasks = []
    for fam in ("insert_dept", "reassign", "delete_order", "duplicate_id",
                "fk_block", "salary", "migrate", "trigger"):
        for v in range(5):
            nd = 2 + (v % 2)
            d_ids = [1, 3, 5][:nd]
            d_names = ["eng", "ops", "sales"][:nd]
            ne = 3
            e_ids = [10, 11, 12]
            e_depts = [0, 0, 1]
            e_sals = [100, 200, 150]
            new_d = 7 + v
            new_e = 13
            sal_val = 300 if v % 2 else 200
            horizon = 1
            goal = None
            gkind = fam
            if fam == "insert_dept":
                goal = f"exists(?d in Dept, d_present(?d) && d_id(?d) == {new_d})"
            elif fam == "reassign":
                goal = "e_present(e2) && e_dept(e2) == 0"
            elif fam == "delete_order":
                goal = "!d_present(d1) && forall(?e in Emp, !(e_present(?e) && e_dept(?e) == 1))"
                horizon = 2
            elif fam == "duplicate_id":
                goal = ("exists(?a in Dept, exists(?b in Dept, ?a != ?b && "
                        "d_present(?a) && d_present(?b) && d_id(?a) == d_id(?b)))")
            elif fam == "fk_block":
                goal = "!d_present(d1) && e_present(e2) && e_dept(e2) == 1"
                horizon = 2
            elif fam == "salary":
                goal = f"e_present(e0) && e_salary(e0) == {sal_val}"
            elif fam == "migrate":
                goal = "!d_present(d1) && e_present(e2) && e_dept(e2) == 0"
                horizon = 2
            elif fam == "trigger":
                goal = f"exists(?d in Dept, d_present(?d) && d_id(?d) == {new_d})"
            tasks.append({
                "name": f"sqlite_{fam}_{v}",
                "family": fam,
                "variant": v,
                "split": "heldout" if v >= 3 else "dev",
                "nd": nd, "ne": ne,
                "d_ids": d_ids, "d_names": d_names,
                "e_ids": e_ids, "e_depts": e_depts, "e_sals": e_sals,
                "new_d_id": new_d, "new_e_id": new_e, "salary_val": sal_val,
                "goal": goal, "goal_kind": gkind,
                "horizon": horizon,
                "unmodeled": fam == "trigger",
                "trigger": fam == "trigger",
            })
    return tasks


def model_goal(cfg, state):
    k = cfg["goal_kind"]
    def present(cls, i):
        return bool(state.get(f"{cls.lower()}_present({cls.lower()}{i})", False))
    kd = cfg["nd"] + 2
    if k == "insert_dept" or k == "trigger":
        return any(present("d", i) and int(state[f"d_id(d{i})"]) == cfg["new_d_id"] for i in range(kd))
    if k == "reassign":
        return present("e", 2) and int(state["e_dept(e2)"]) == 0
    if k == "delete_order":
        return (not present("d", 1)) and not any(present("e", i) and int(state[f"e_dept(e{i})"]) == 1 for i in range(cfg["ne"] + 2))
    if k == "duplicate_id":
        ids = [int(state[f"d_id(d{i})"]) for i in range(kd) if present("d", i)]
        return len(ids) != len(set(ids))
    if k == "fk_block":
        return (not present("d", 1)) and present("e", 2) and int(state["e_dept(e2)"]) == 1
    if k == "salary":
        return present("e", 0) and int(state["e_salary(e0)"]) == cfg["salary_val"]
    if k == "migrate":
        return (not present("d", 1)) and present("e", 2) and int(state["e_dept(e2)"]) == 0
    return False


def native_goal(cfg, conn):
    k = cfg["goal_kind"]
    one = lambda q, p=(): conn.execute(q, p).fetchone()
    if k in ("insert_dept", "trigger"):
        return bool(one("SELECT 1 FROM dept WHERE id=?", (cfg["new_d_id"],)))
    if k == "reassign":
        r = one("SELECT dept_id FROM emp WHERE id=?", (cfg["e_ids"][2],))
        return bool(r) and r[0] == cfg["d_ids"][0]
    if k == "delete_order":
        return (not one("SELECT 1 FROM dept WHERE id=?", (cfg["d_ids"][1],))) and \
               (not one("SELECT 1 FROM emp WHERE dept_id=?", (cfg["d_ids"][1],)))
    if k == "duplicate_id":
        # PK constraint makes duplicate ids impossible; goal is unsatisfiable.
        return bool(one("SELECT 1 FROM (SELECT id FROM dept GROUP BY id HAVING COUNT(*)>1)"))
    if k == "fk_block":
        r = one("SELECT dept_id FROM emp WHERE id=?", (cfg["e_ids"][2],))
        return (not one("SELECT 1 FROM dept WHERE id=?", (cfg["d_ids"][1],))) and \
               bool(r) and r[0] == cfg["d_ids"][1]
    if k == "salary":
        r = one("SELECT salary FROM emp WHERE id=?", (cfg["e_ids"][0],))
        return bool(r) and r[0] == cfg["salary_val"]
    if k == "migrate":
        r = one("SELECT dept_id FROM emp WHERE id=?", (cfg["e_ids"][2],))
        return (not one("SELECT 1 FROM dept WHERE id=?", (cfg["d_ids"][1],))) and bool(r) and r[0] == cfg["d_ids"][0]
    return False


# ------------------------------- evaluation ---------------------------------

def run_task(cfg, sample_all=True):
    spec = build_spec(cfg)
    path = SPECDIR / f"{cfg['name']}.json"
    path.write_text(json.dumps(spec, indent=2))
    init, err = cli("simulate", path, "--steps", "0")
    if init is None:
        return {"task": cfg["name"], "error": err}
    mstate = init["final_state"]
    init_state = init["final_state"]
    conn = make_db(cfg)
    nproj = norm_proj(projection(conn))
    mproj = norm_proj(model_projection(mstate))
    init_match = nproj == mproj

    # planning
    plan_res, perr = cli("plan", path, "--algo", "bfs", "--horizon", cfg["horizon"], "--budget", "200000")
    planned = bool(plan_res and plan_res.get("found"))
    labels = plan_res["plan"] if planned else []
    verdict = None
    replay_ok = True
    step_matches = True
    if planned:
        v, verr = cli("checkplan", path, "--actions", ";".join(labels))
        verdict = v["verdict"] if v else "ERROR"
        for k in range(1, len(labels) + 1):
            prefix = labels[:k]
            m, _ = cli("simulate", path, "--actions", ";".join(prefix), "--steps", str(k))
            if m is None:
                step_matches = False
                break
            ok, _ = native_apply(conn, mstate, labels[k - 1])
            if not ok:
                replay_ok = False
                break
            np = norm_proj(projection(conn))
            mp = norm_proj(model_projection(m["final_state"]))
            if np != mp:
                step_matches = False
            mstate = m["final_state"]
        goal_native = native_goal(cfg, conn)
    else:
        goal_native = False

    # fidelity at the initial state
    comp, _ = cli("compile", path, "--json")
    all_actions = [a["label"] for a in (comp or {}).get("actions", [])]
    if sample_all:
        sample = all_actions[:45]
    else:
        sample = all_actions[:15]
    fresh = make_db(cfg)
    base_proj = norm_proj(projection(fresh))
    fid = []
    for label in sample:
        v, _ = cli("checkplan", path, "--actions", label)
        pred = v["verdict"] if v else "ERROR"
        if pred == "SAFE":
            m, _ = cli("simulate", path, "--actions", label, "--steps", "1")
            mp = norm_proj(model_projection(m["final_state"])) if m else None
        else:
            mp = None
        nok, np_, nerr = native_dryrun(fresh, init_state, label)
        npn = norm_proj(np_) if np_ else None
        match_success = ((pred == "SAFE") == nok) if pred in ("SAFE", "UNSAFE") else None
        match_state = (mp == npn) if (pred == "SAFE" and nok and mp is not None) else None
        fid.append({"action": label, "predicted": pred, "native_ok": nok,
                    "match_success": match_success, "match_state": match_state,
                    "native_error": nerr})
    known = [f for f in fid if f["match_success"] is not None]
    succ_ok = sum(1 for f in known if f["match_success"])
    state_known = [f for f in fid if f["match_state"] is not None]
    state_ok = sum(1 for f in state_known if f["match_state"])

    # one-step greedy baseline using the model
    greedy_success = False
    av, _ = cli("actions", path)
    avail = [a["action"] for a in (av or {}).get("actions", [])]
    for label in avail:
        m, _ = cli("simulate", path, "--actions", label, "--steps", "1")
        if m is None:
            continue
        viol = [v for s in m["trace"] for v in s["violations"]]
        if not viol and model_goal(cfg, m["final_state"]):
            greedy_success = True
            break
    if not planned:
        greedy_success = greedy_success or model_goal(cfg, init_state)

    return {
        "task": cfg["name"], "family": cfg["family"], "split": cfg["split"],
        "horizon": cfg["horizon"], "slots": (comp or {}).get("slots"),
        "ground_actions": (comp or {}).get("ground_actions"),
        "initial_projection_match": init_match,
        "planned": planned,
        "plan": labels,
        "plan_verdict": verdict,
        "plan_complete": (plan_res or {}).get("complete"),
        "plan_termination": (plan_res or {}).get("termination"),
        "native_replay_ok": replay_ok,
        "native_step_projections_match": step_matches,
        "native_goal_reached": goal_native,
        "task_success": bool(planned and verdict == "SAFE" and replay_ok and step_matches and goal_native),
        "expected_unknown": cfg.get("unmodeled", False),
        "greedy_success": greedy_success,
        "native_execs_to_validate": len(labels),
        "fidelity": {
            "transitions": len(fid),
            "success_compared": len(known),
            "success_matches": succ_ok,
            "state_compared": len(state_known),
            "state_matches": state_ok,
            "unknown": sum(1 for f in fid if f["predicted"] == "UNKNOWN"),
            "records": fid,
        },
    }


def main():
    SPECDIR.mkdir(parents=True, exist_ok=True)
    tasks = make_tasks()
    limit = int(os.environ.get("SQLITE_LIMIT", "0"))
    if limit > 0:
        tasks = tasks[:limit]
    results = []
    for i, cfg in enumerate(tasks):
        r = run_task(cfg)
        results.append(r)
        print(f"[{i+1}/{len(tasks)}] {r.get('task')} planned={r.get('planned')} "
              f"success={r.get('task_success')} fid={r.get('fidelity',{}).get('success_matches')}/"
              f"{r.get('fidelity',{}).get('success_compared')}", flush=True)
    out = {"domain": "sqlite", "tasks": len(results), "results": results}
    (RAWDIR / "sqlite_results.json").write_text(json.dumps(out, indent=2))
    # aggregates
    def agg(rs):
        return {
            "tasks": len(rs),
            "initial_projection_match": sum(1 for r in rs if r.get("initial_projection_match")),
            "planned": sum(1 for r in rs if r.get("planned")),
            "plan_safe": sum(1 for r in rs if r.get("plan_verdict") == "SAFE"),
            "task_success": sum(1 for r in rs if r.get("task_success")),
            "native_goal_reached": sum(1 for r in rs if r.get("native_goal_reached")),
            "expected_unknown": sum(1 for r in rs if r.get("expected_unknown")),
            "greedy_success": sum(1 for r in rs if r.get("greedy_success")),
            "fid_transitions": sum(r.get("fidelity",{}).get("transitions",0) for r in rs),
            "fid_success_compared": sum(r.get("fidelity",{}).get("success_compared",0) for r in rs),
            "fid_success_matches": sum(r.get("fidelity",{}).get("success_matches",0) for r in rs),
            "fid_state_compared": sum(r.get("fidelity",{}).get("state_compared",0) for r in rs),
            "fid_state_matches": sum(r.get("fidelity",{}).get("state_matches",0) for r in rs),
            "fid_unknown": sum(r.get("fidelity",{}).get("unknown",0) for r in rs),
        }
    out["summary_all"] = agg(results)
    out["summary_dev"] = agg([r for r in results if r.get("split") == "dev"])
    out["summary_heldout"] = agg([r for r in results if r.get("split") == "heldout"])
    (RAWDIR / "sqlite_results.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in ("summary_all", "summary_dev", "summary_heldout")}, indent=2))


if __name__ == "__main__":
    main()
