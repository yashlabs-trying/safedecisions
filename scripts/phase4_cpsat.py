"""Bounded-horizon CP-SAT encoding and comparison on Phase 4 SQLite tasks."""
import json
import sys
import time
from pathlib import Path

from ortools.sat.python import cp_model

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_bench as ab
import phase4_suite as p4
import sqlite_world as sw

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
OUT = ROOT / "reports/phase4/raw"
D = ["d0", "d1", "d2", "d3", "d4"]
E = ["e0", "e1", "e2", "e3", "e4"]
NAMES = ["eng", "ops", "sales"]


def ground_actions(spec, cfg):
    acts = []
    for a in spec["actions"]:
        domains = []
        for p in a["params"]:
            if p["type"] in spec["types"]:
                domains.append(list(spec["types"][p["type"]]))
            elif p["type"] in spec["enums"]:
                domains.append(list(spec["enums"][p["type"]]))
            else:
                domains.append(list(p.get("values", [])))
        if any(not d for d in domains):
            continue
        import itertools
        for vals in itertools.product(*domains):
            acts.append((a["name"], list(vals), f"{a['name']}({','.join(map(str, vals))})"))
    return acts


def build_model(task, cfg, actions, horizon):
    m = cp_model.CpModel()
    nd, ne = len(D), len(E)
    # state variables: [time][slot]
    dpre = [[m.NewBoolVar(f"dp_{t}_{i}") for i in range(nd)] for t in range(horizon + 1)]
    did = [[m.NewIntVar(0, 10000, f"di_{t}_{i}") for i in range(nd)] for t in range(horizon + 1)]
    dnm = [[m.NewIntVar(0, 2, f"dn_{t}_{i}") for i in range(nd)] for t in range(horizon + 1)]
    epre = [[m.NewBoolVar(f"ep_{t}_{i}") for i in range(ne)] for t in range(horizon + 1)]
    eid = [[m.NewIntVar(0, 10000, f"ei_{t}_{i}") for i in range(ne)] for t in range(horizon + 1)]
    edep = [[m.NewIntVar(-1, 3, f"ed_{t}_{i}") for i in range(ne)] for t in range(horizon + 1)]
    esal = [[m.NewIntVar(0, 100000, f"es_{t}_{i}") for i in range(ne)] for t in range(horizon + 1)]

    def init_d(i, present, ident, name):
        m.Add(dpre[0][i] == present)
        m.Add(did[0][i] == ident)
        if present:
            m.Add(dnm[0][i] == NAMES.index(name))
        else:
            m.Add(dnm[0][i] == 0)

    def init_e(i, present, ident, dept, sal):
        m.Add(epre[0][i] == present)
        m.Add(eid[0][i] == ident)
        m.Add(edep[0][i] == dept)
        m.Add(esal[0][i] == sal)

    for i in range(nd):
        if i < len(cfg["d_ids"]):
            init_d(i, 1, cfg["d_ids"][i], cfg["d_names"][i])
        else:
            init_d(i, 0, 0, "eng")
    for i in range(ne):
        if i < len(cfg["e_ids"]):
            init_e(i, 1, cfg["e_ids"][i], cfg["e_depts"][i], cfg["e_sals"][i])
        else:
            init_e(i, 0, 0, -1, 0)

    act = [[m.NewBoolVar(f"a_{t}_{k}") for k in range(len(actions))] for t in range(horizon)]
    none = [m.NewBoolVar(f"none_{t}") for t in range(horizon)]
    for t in range(horizon):
        m.Add(sum(act[t]) <= 1)
        m.Add(sum(act[t]) == 0).OnlyEnforceIf(none[t])
        m.Add(sum(act[t]) >= 1).OnlyEnforceIf(none[t].Not())
        for i in range(nd):
            m.Add(dpre[t + 1][i] == dpre[t][i]).OnlyEnforceIf(none[t])
            m.Add(did[t + 1][i] == did[t][i]).OnlyEnforceIf(none[t])
            m.Add(dnm[t + 1][i] == dnm[t][i]).OnlyEnforceIf(none[t])
        for i in range(ne):
            m.Add(epre[t + 1][i] == epre[t][i]).OnlyEnforceIf(none[t])
            m.Add(eid[t + 1][i] == eid[t][i]).OnlyEnforceIf(none[t])
            m.Add(edep[t + 1][i] == edep[t][i]).OnlyEnforceIf(none[t])
            m.Add(esal[t + 1][i] == esal[t][i]).OnlyEnforceIf(none[t])

    def frame(t, a, dx=(), ex=()):
        for i in range(nd):
            if i in dx:
                continue
            m.Add(dpre[t + 1][i] == dpre[t][i]).OnlyEnforceIf(a)
            m.Add(did[t + 1][i] == did[t][i]).OnlyEnforceIf(a)
            m.Add(dnm[t + 1][i] == dnm[t][i]).OnlyEnforceIf(a)
        for i in range(ne):
            if i in ex:
                continue
            m.Add(epre[t + 1][i] == epre[t][i]).OnlyEnforceIf(a)
            m.Add(eid[t + 1][i] == eid[t][i]).OnlyEnforceIf(a)
            m.Add(edep[t + 1][i] == edep[t][i]).OnlyEnforceIf(a)
            m.Add(esal[t + 1][i] == esal[t][i]).OnlyEnforceIf(a)

    def slot(s):
        return int(str(s)[1:])

    for t in range(horizon):
        for k, (op, vals, label) in enumerate(actions):
            a = act[t][k]
            if op == "insert_dept":
                s, ident, name = slot(vals[0]), int(vals[1]), vals[2]
                if not (0 <= s < nd):
                    print("BAD_DEPT", label, s, nd, flush=True)
                    raise SystemExit(2)
                frame(t, a, dx={s})
                m.Add(dpre[t][s] == 0).OnlyEnforceIf(a)
                for j in range(nd):
                    m.Add(did[t][j] != ident).OnlyEnforceIf([a, dpre[t][j]])
                m.Add(dpre[t + 1][s] == 1).OnlyEnforceIf(a)
                m.Add(did[t + 1][s] == ident).OnlyEnforceIf(a)
                m.Add(dnm[t + 1][s] == NAMES.index(name)).OnlyEnforceIf(a)
            elif op == "delete_dept":
                s = slot(vals[0])
                frame(t, a, dx={s})
                m.Add(dpre[t][s] == 1).OnlyEnforceIf(a)
                for j in range(ne):
                    m.Add(edep[t][j] != s).OnlyEnforceIf([a, epre[t][j]])
                m.Add(dpre[t + 1][s] == 0).OnlyEnforceIf(a)
            elif op == "insert_emp":
                s, ident, dslot, sal = slot(vals[0]), int(vals[1]), int(vals[2]), int(vals[3])
                frame(t, a, ex={s})
                m.Add(epre[t][s] == 0).OnlyEnforceIf(a)
                for j in range(ne):
                    m.Add(eid[t][j] != ident).OnlyEnforceIf([a, epre[t][j]])
                if dslot >= 0:
                    m.Add(dpre[t][dslot] == 1).OnlyEnforceIf(a)
                m.Add(sal >= 0).OnlyEnforceIf(a)
                m.Add(epre[t + 1][s] == 1).OnlyEnforceIf(a)
                m.Add(eid[t + 1][s] == ident).OnlyEnforceIf(a)
                m.Add(edep[t + 1][s] == dslot).OnlyEnforceIf(a)
                m.Add(esal[t + 1][s] == sal).OnlyEnforceIf(a)
            elif op == "delete_emp":
                s = slot(vals[0])
                frame(t, a, ex={s})
                m.Add(epre[t][s] == 1).OnlyEnforceIf(a)
                m.Add(epre[t + 1][s] == 0).OnlyEnforceIf(a)
            elif op == "update_emp_dept":
                s, dslot = slot(vals[0]), int(vals[1])
                frame(t, a, ex={s})
                m.Add(epre[t][s] == 1).OnlyEnforceIf(a)
                if dslot >= 0:
                    m.Add(dpre[t][dslot] == 1).OnlyEnforceIf(a)
                m.Add(edep[t + 1][s] == dslot).OnlyEnforceIf(a)
            elif op == "update_emp_salary":
                s, sal = slot(vals[0]), int(vals[1])
                frame(t, a, ex={s})
                m.Add(epre[t][s] == 1).OnlyEnforceIf(a)
                m.Add(esal[t + 1][s] == sal).OnlyEnforceIf(a)
            else:
                m.Add(a == 0)

    # goal at final time
    k = cfg["goal_kind"]
    H = horizon
    def bool_and(name, *lits):
        b = m.NewBoolVar(name)
        m.AddBoolAnd(list(lits)).OnlyEnforceIf(b)
        m.AddBoolOr([lit.Not() for lit in lits] + [b])
        return b

    gs = []
    if k in ("insert_dept", "trigger"):
        for i in range(nd):
            eq = m.NewBoolVar(f"eq_{i}")
            m.Add(did[H][i] == cfg["new_d_id"]).OnlyEnforceIf(eq)
            m.Add(did[H][i] != cfg["new_d_id"]).OnlyEnforceIf(eq.Not())
            gs.append(bool_and(f"g_{i}", dpre[H][i], eq))
        m.AddBoolOr(gs)
    elif k == "reassign":
        m.Add(epre[H][2] == 1)
        m.Add(edep[H][2] == 0)
    elif k == "delete_order":
        m.Add(dpre[H][1] == 0)
        for j in range(ne):
            m.Add(edep[H][j] != 1).OnlyEnforceIf(epre[H][j])
    elif k == "duplicate_id":
        dup = []
        for i in range(nd):
            for j in range(i + 1, nd):
                eq = m.NewBoolVar(f"dupeq_{i}_{j}")
                m.Add(did[H][i] == did[H][j]).OnlyEnforceIf(eq)
                m.Add(did[H][i] != did[H][j]).OnlyEnforceIf(eq.Not())
                dup.append(bool_and(f"dup_{i}_{j}", dpre[H][i], dpre[H][j], eq))
        m.AddBoolOr(dup)
    elif k == "fk_block":
        m.Add(dpre[H][1] == 0)
        m.Add(epre[H][2] == 1)
        m.Add(edep[H][2] == 1)
    elif k == "salary":
        m.Add(epre[H][0] == 1)
        m.Add(esal[H][0] == cfg["salary_val"])
    elif k == "migrate":
        m.Add(dpre[H][1] == 0)
        m.Add(epre[H][2] == 1)
        m.Add(edep[H][2] == 0)
    else:
        m.Add(0 == 1)

    m.Minimize(sum(act[t][k] for t in range(horizon) for k in range(len(actions))))
    return m, act


def solve_task(task, cfg, actions):
    horizon = cfg["horizon"]
    t0 = time.time()
    m, act = build_model(task, cfg, actions, horizon)
    build = time.time() - t0
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    solver.parameters.num_search_workers = 1
    status = solver.Solve(m)
    solve = time.time() - t0 - build
    plan = []
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for t in range(horizon):
            for k in range(len(actions)):
                if solver.Value(act[t][k]):
                    plan.append(actions[k][2])
    return {
        "status": solver.StatusName(status),
        "feasible": status in (cp_model.OPTIMAL, cp_model.FEASIBLE),
        "plan": plan,
        "build_s": build,
        "solve_s": solve,
        "wall_s": time.time() - t0,
    }


def main():
    cfgs = [c for c in sw.make_tasks() if c["name"] not in p4.used]
    tasks = [p4.p3.build_task("sqlite", c) for c in cfgs]
    rows = []
    for t in tasks:
        cfg = t["cfg"]
        if cfg.get("unmodeled"):
            rows.append({"task": cfg["name"], "family": cfg["family"],
                         "unsupported": True, "success": False,
                         "status": "UNSUPPORTED", "plan": [], "native_ops": 0,
                         "wall_s": 0.0, "build_s": 0.0, "solve_s": 0.0})
            continue
        spec = json.loads(t["spec"].read_text())
        actions = ground_actions(spec, cfg)
        r = solve_task(t, cfg, actions)
        env = ab.make_env(t)
        replay_ok = True
        for a in r["plan"]:
            ok, _ = env.apply(a)
            if not ok:
                replay_ok = False
                break
        goal = env.goal()
        safe = env.safety()
        ops = env.native_ops
        env.close()
        r.update({"task": cfg["name"], "family": cfg["family"],
                  "supported": True, "success": bool(goal and safe and replay_ok),
                  "goal": goal, "safety": safe, "replay_ok": replay_ok,
                  "native_ops": ops, "plan_len": len(r["plan"]),
                  "actions": len(actions)})
        rows.append(r)

    supported = [r for r in rows if r.get("supported")]
    out = {
        "condition": "ortools_cp_sat",
        "horizon_note": "native task horizon, bounded action selection, one action per step",
        "summary": {
            "tasks": len(rows), "supported": len(supported),
            "solved": sum(1 for r in supported if r["success"]),
            "infeasible_proved": sum(1 for r in supported if r["status"] == "INFEASIBLE"),
            "unsupported": sum(1 for r in rows if r.get("unsupported")),
            "native_ops": sum(r["native_ops"] for r in supported),
            "build_s": sum(r["build_s"] for r in supported),
            "solve_s": sum(r["solve_s"] for r in supported),
            "wall_s": sum(r["wall_s"] for r in rows),
        },
        "rows": rows,
    }
    (OUT / "cpsat.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))
    for r in rows:
        print(r["task"], r.get("status"), r.get("success"), r.get("plan"), r.get("native_ops"))


if __name__ == "__main__":
    main()
