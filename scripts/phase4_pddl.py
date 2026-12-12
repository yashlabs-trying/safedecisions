"""PDDL encoder + Fast Downward comparison on the encodable Git subset."""
import json
import subprocess
import tempfile
import time
from pathlib import Path

import agent_bench as ab
import phase4_suite as p4
import git_world as gw

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
OUT = ROOT / "reports/phase4/raw"
FD = ROOT / "upstream/downward/fast-downward.py"
BF = ["main_f0", "main_f1", "main_f2", "topic_f0", "topic_f1", "topic_f2"]


def val_obj(v):
    return f"v{int(v)}"


def make_domain():
    lines = ["(define (domain safedecisions-git)",
             "(:requirements :strips)",
             "(:predicates (head ?b ?v) (wt ?b ?v))",
             "(:constants main_f0 main_f1 main_f2 topic_f0 topic_f1 topic_f2 v0 v1 v2 v3)"]
    # modify each non-protected branch-file to each non-zero version
    for i, bf in enumerate(BF):
        if i == 0:
            continue
        for v in (1, 2, 3):
            lines.append(f"(:action modify_{bf}_{v} :parameters (?old) "
                         f":precondition (wt {bf} ?old) "
                         f":effect (and (not (wt {bf} ?old)) (wt {bf} {val_obj(v)})))")
    # revert
    for bf in BF:
        lines.append(f"(:action revert_{bf} :parameters (?h ?w) "
                     f":precondition (and (head {bf} ?h) (wt {bf} ?w)) "
                     f":effect (and (not (wt {bf} ?w)) (wt {bf} ?h)))")
    # commit main/topic: copy wt to head for 3 files
    for branch, idxs in (("main", (0, 1, 2)), ("topic", (3, 4, 5))):
        params = " ".join(f"?o{k} ?h{k}" for k in range(3))
        pre = " ".join(f"(head {BF[base]} ?o{k}) (wt {BF[base]} ?h{k})"
                       for k, base in enumerate(idxs))
        eff = " ".join(f"(not (head {BF[base]} ?o{k})) (head {BF[base]} ?h{k})"
                       for k, base in enumerate(idxs))
        lines.append(f"(:action commit_{branch} :parameters ({params}) "
                     f":precondition (and {pre}) :effect (and {eff}))")
    lines.append(")")
    return "\n".join(lines)


def make_problem(t):
    cfg = t["cfg"]
    lines = ["(define (problem p) (:domain safedecisions-git)",
             "(:init"]
    for i, bf in enumerate(BF):
        h = int(cfg["head"][i]) if i < len(cfg["head"]) else 0
        w = int(cfg["wt"][i]) if i < len(cfg["wt"]) else 0
        lines.append(f"(head {bf} {val_obj(h)})")
        lines.append(f"(wt {bf} {val_obj(w)})")
    lines.append(")")
    k = cfg["goal_kind"]
    f = cfg["file"]
    fi = int(f[1])
    main = BF[fi]
    topic = BF[3 + fi]
    v = int(cfg.get("goal_value", cfg.get("value", 1)))
    if k == "head_main":
        goal = f"(head {main} {val_obj(v)})"
    elif k == "head_topic":
        goal = f"(head {topic} {val_obj(v)})"
    elif k == "isolation":
        goal = f"(and (head {topic} {val_obj(v)}) (head {main} v0))"
    elif k == "clean_main":
        goal = "(or " + " ".join(f"(and (head {main} v{n}) (wt {main} v{n}))" for n in range(4)) + ")"
    else:
        return None
    lines.append(f"(:goal {goal}))")
    return "\n".join(lines)


def parse_plan(text):
    plan = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("["):
            continue
        if line.startswith("("):
            inner = line.strip("()").strip()
            parts = inner.split()
        else:
            parts = line.split()
            if parts and parts[-1].startswith("("):
                parts = parts[:-1]
        if not parts:
            continue
        name, args = parts[0], parts[1:]
        if name.startswith("modify_"):
            prefix, v = name.rsplit("_", 1)
            bf = prefix[len("modify_"):]
            label = f"modify({bf},{v})"
        elif name.startswith("revert_"):
            bf = name[len("revert_"):]
            label = f"revert({bf})"
        elif name in ("commit_main", "commit_topic"):
            label = f"{name}()"
        else:
            continue
        plan.append(label)
    return plan


def execute(t, plan):
    env = ab.make_env(t)
    for a in plan:
        ok, _ = env.apply(a)
        if not ok:
            env.close()
            return False, env.native_ops
    ok = env.goal()
    ops = env.native_ops
    env.close()
    return ok, ops


def main():
    tasks = p4.p4_tasks() if hasattr(p4, "p4_tasks") else None
    if tasks is None:
        import sqlite_world as sw
        used = p4.used
        sql = [c for c in sw.make_tasks() if c["name"] not in used]
        git = [c for c in gw.make_tasks() if c["name"] not in used]
        tasks = [p4.p3.build_task("sqlite", c) for c in sql] + \
                [p4.p3.build_task("git", c) for c in git]
    tasks = [t for t in tasks if t["domain"] == "git"]
    dom = make_domain()
    rows = []
    for t in tasks:
        prob = make_problem(t)
        if prob is None:
            rows.append({"task": t["cfg"]["name"], "supported": False, "reason": "family not encoded"})
            continue
        tmp = tempfile.mkdtemp(prefix="p4pddl_")
        dp = Path(tmp) / "domain.pddl"
        pp = Path(tmp) / "problem.pddl"
        dp.write_text(dom)
        pp.write_text(prob)
        t0 = time.time()
        try:
            p = subprocess.run(["python3", str(FD), "--build", "release",
                                "--alias", "lama-first", str(dp), str(pp)],
                               capture_output=True, text=True, timeout=60)
            out = p.stdout + p.stderr
            plan = parse_plan(out)
            ok, ops = execute(t, plan) if plan else (False, 0)
            rows.append({
                "task": t["cfg"]["name"], "supported": True, "success": ok,
                "plan": plan, "plan_len": len(plan), "native_ops": ops,
                "wall": time.time() - t0, "fd_exit": p.returncode,
                "fd_solution": "Solution found" in out,
            })
        except subprocess.TimeoutExpired:
            rows.append({"task": t["cfg"]["name"], "supported": True, "success": False,
                         "timeout": True, "wall": time.time() - t0})
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)
    supported = [r for r in rows if r.get("supported")]
    out = {"condition": "fast_downward", "search": "lama-first",
           "summary": {"tasks": len(rows), "supported": len(supported),
                       "solved": sum(1 for r in supported if r.get("success")),
                       "native_ops": sum(r.get("native_ops", 0) for r in supported),
                       "wall": sum(r.get("wall", 0) for r in supported)},
           "rows": rows}
    (OUT / "fast_downward.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
