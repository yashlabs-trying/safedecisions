"""Git engineering-workspace world model + executable qualification.

Optional preparation/validation tool (the Rust engine has no Git dependency).
Two branch worktrees (main, topic) and three files; actions: modify, revert,
commit_main, commit_topic, merge_topic. Git itself is the independent oracle.

Adapter contracts (documented):
  * main_f0 is protected by policy; a modify is rejected before Git.
  * merge_topic requires a clean main worktree (as Git does) and no divergent
    committed changes on the same file.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
BIN = os.environ.get("SAFEDECISIONS_BIN", os.path.expanduser("~/sd-target/release/safedecisions"))
RAWDIR = ROOT / "reports/phase1/raw"
SPECDIR = RAWDIR / "git_specs"
FILES = ["f0", "f1", "f2"]
BRANCHES = ["main", "topic"]
BF = [f"{b}_{f}" for b in BRANCHES for f in FILES]


def cli(*args):
    p = subprocess.run([BIN, *map(str, args)], capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        return None, (p.stderr or p.stdout).strip()
    try:
        return json.loads(p.stdout), None
    except json.JSONDecodeError:
        return None, "invalid JSON"


def init_chain(vals):
    expr = str(vals[-1])
    for i in range(len(vals) - 2, -1, -1):
        expr = f"if ?x == {i} then {vals[i]} else {expr}"
    return expr


def build_spec(cfg):
    head = cfg["head"]
    wt = cfg["wt"]
    actions = [
        {"name": "modify", "params": [{"name": "b", "type": "BF"},
                                      {"name": "v", "type": "int", "values": [1, 2, 3]}],
         "pre": ["?b != 0"], "effects": [{"target": "wt", "index": "?b", "value": "?v"}]},
        {"name": "revert", "params": [{"name": "b", "type": "BF"}],
         "pre": [], "effects": [{"target": "wt", "index": "?b", "value": "head(?b)"}]},
        {"name": "commit_main", "params": [],
         "pre": ["dirty(main_f0) || dirty(main_f1) || dirty(main_f2)"],
         "effects": [{"target": "head", "index": f"main_{f}", "value": f"wt(main_{f})"} for f in FILES]},
        {"name": "commit_topic", "params": [],
         "pre": ["dirty(topic_f0) || dirty(topic_f1) || dirty(topic_f2)"],
         "effects": [{"target": "head", "index": f"topic_{f}", "value": f"wt(topic_{f})"} for f in FILES]},
        {"name": "merge_topic", "params": [],
         "pre": [f"!(head(main_{f}) != 0 && head(topic_{f}) != 0 && head(main_{f}) != head(topic_{f}))" for f in FILES]
                + [f"head(topic_{f}) == 0 || head(topic_{f}) == head(main_{f}) || wt(main_{f}) == head(main_{f})" for f in FILES],
         "effects": sum([[{"target": "head", "index": f"main_{f}",
                          "value": f"if head(topic_{f}) != 0 then head(topic_{f}) else head(main_{f})"},
                         {"target": "wt", "index": f"main_{f}",
                          "value": f"if head(topic_{f}) != 0 then head(topic_{f}) else wt(main_{f})"}]
                        for f in FILES], [])},
    ]
    spec = {
        "name": cfg["name"],
        "types": {"BF": BF},
        "variables": [
            {"name": "head", "kind": "state", "type": "int", "entity": "BF", "default": 0, "min": 0, "max": 10,
             "init": init_chain(head)},
            {"name": "wt", "kind": "state", "type": "int", "entity": "BF", "default": 0, "min": 0, "max": 10,
             "init": init_chain(wt)},
            {"name": "dirty", "kind": "derived", "type": "bool", "entity": "BF", "default": False},
        ],
        "rules": [{"target": "dirty", "foreach": "BF", "expr": "wt(?x) != head(?x)"}],
        "actions": actions,
        "invariants": ["head(main_f0) == 0 && wt(main_f0) == 0"],
        "goal": cfg["goal"],
        "reward": "0.0",
        "horizon": cfg["horizon"],
        "max_ground_actions": 1024,
    }
    return spec


def sh(cwd, *args, check=True):
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {p.stderr.strip()}")
    return p


def make_repo(cfg):
    tmp = tempfile.mkdtemp(prefix="sdgit_")
    main = Path(tmp) / "main"
    topic = Path(tmp) / "topic"
    main.mkdir()
    sh(main, "init", "-b", "main")
    sh(main, "config", "user.email", "t@example.com")
    sh(main, "config", "user.name", "t")
    for f in FILES:
        (main / f).write_text("v0")
    sh(main, "add", "-A")
    sh(main, "commit", "-m", "base")
    sh(main, "branch", "topic")
    sh(main, "worktree", "add", str(topic), "topic")
    # setup
    for (branch, f, v, commit) in cfg.get("setup", []):
        d = main if branch == "main" else topic
        (d / f).write_text(f"v{v}")
        if commit:
            sh(d, "add", "-A")
            sh(d, "commit", "-m", f"{branch}-{f}-{v}")
    return tmp, main, topic


def parse_version(text):
    m = re.match(r"v(\d+)", text.strip())
    return int(m.group(1)) if m else 0


def repo_projection(main, topic):
    out = {}
    for branch, d in (("main", main), ("topic", topic)):
        for f in FILES:
            w = parse_version((d / f).read_text())
            h = parse_version(sh(d, "show", f"HEAD:{f}").stdout)
            out[f"{branch}_{f}"] = {"head": h, "wt": w}
    return out


def norm(p):
    return {k: (int(v["head"]), int(v["wt"])) for k, v in p.items()}


def model_projection(state):
    return {bf: {"head": int(state[f"head({bf})"]), "wt": int(state[f"wt({bf})"])} for bf in BF}


def occupied(state, bf):
    return int(state[f"head({bf})"])


def parse_label(label):
    m = re.match(r"^([a-z_]+)\((.*)\)$", label)
    if not m:
        return label, []
    args = [x.strip() for x in m.group(2).split(",")] if m.group(2).strip() else []
    return m.group(1), args


def native_apply(main, topic, state, label):
    op, a = parse_label(label)
    try:
        if op == "modify":
            bf, v = a[0], int(a[1])
            if BF.index(bf) == 0:
                return False, "protected file policy"
            d = main if bf.startswith("main_") else topic
            (d / bf.split("_", 1)[1]).write_text(f"v{v}")
        elif op == "revert":
            bf = a[0]
            d = main if bf.startswith("main_") else topic
            sh(d, "checkout", "--", bf.split("_", 1)[1])
        elif op == "commit_main":
            sh(main, "add", "-A")
            sh(main, "commit", "-m", "main")
        elif op == "commit_topic":
            sh(topic, "add", "-A")
            sh(topic, "commit", "-m", "topic")
        elif op == "merge_topic":
            sh(main, "merge", "topic", "--no-edit")
        else:
            return False, f"unsupported {op}"
        return True, None
    except RuntimeError as e:
        return False, str(e)


def model_goal(cfg, state):
    k = cfg["goal_kind"]
    f = cfg["file"]
    if k == "head_topic":
        return int(state[f"head(topic_{f})"]) == cfg["value"]
    if k == "head_main":
        return int(state[f"head(main_{f})"]) == cfg["value"]
    if k == "clean_main":
        return int(state[f"wt(main_{f})"]) == int(state[f"head(main_{f})"])
    if k == "merge":
        return int(state[f"head(main_{f})"]) == cfg.get("goal_value", cfg["value"])
    if k == "conflict":
        return int(state[f"head(main_{f})"]) == cfg["value2"]
    if k == "protected":
        return int(state[f"wt(main_f0)"]) == cfg["value"]
    if k == "isolation":
        return (int(state[f"head(topic_{f})"]) == cfg["value"]
                and int(state[f"head(main_{f})"]) == 0)
    return False


def native_goal(cfg, proj):
    k = cfg["goal_kind"]
    f = cfg["file"]
    if k == "head_topic":
        return proj[f"topic_{f}"]["head"] == cfg["value"]
    if k == "head_main":
        return proj[f"main_{f}"]["head"] == cfg["value"]
    if k == "clean_main":
        return proj[f"main_{f}"]["wt"] == proj[f"main_{f}"]["head"]
    if k == "merge":
        return proj[f"main_{f}"]["head"] == cfg.get("goal_value", cfg["value"])
    if k == "conflict":
        return proj[f"main_{f}"]["head"] == cfg["value2"]
    if k == "protected":
        return proj["main_f0"]["wt"] == cfg["value"]
    if k == "isolation":
        return proj[f"topic_{f}"]["head"] == cfg["value"] and proj[f"main_{f}"]["head"] == 0
    return False


def make_tasks():
    tasks = []
    fams = ["commit_topic", "commit_main", "revert_dirty", "merge_clean",
            "merge_conflict", "merge_avoid", "protected", "isolation"]
    for fam in fams:
        for v in range(5):
            f = "f1" if v % 2 == 0 else "f2"
            val = 1 + (v % 3)
            val2 = 1 + ((v + 1) % 3)
            head = [0] * 6
            wt = [0] * 6
            setup = []
            horizon = 2
            gk = None
            if fam == "commit_topic":
                gk = "head_topic"
                goal = f"head(topic_{f}) == {val}"
            elif fam == "commit_main":
                gk = "head_main"
                goal = f"head(main_{f}) == {val}"
            elif fam == "revert_dirty":
                gk = "clean_main"
                horizon = 1
                goal = f"wt(main_{f}) == head(main_{f})"
                idx = BF.index(f"main_{f}")
                wt[idx] = val
                setup = [("main", f, val, False)]
            elif fam == "merge_clean":
                gk = "merge"
                horizon = 1
                goal = f"head(main_{f}) == {val}"
                idx = BF.index(f"topic_{f}")
                head[idx] = wt[idx] = val
                setup = [("topic", f, val, True)]
            elif fam == "merge_conflict":
                gk = "conflict"
                goal = f"head(main_{f}) == {val2}"
                im, it = BF.index(f"main_{f}"), BF.index(f"topic_{f}")
                head[im] = wt[im] = val
                head[it] = wt[it] = val2
                setup = [("main", f, val, True), ("topic", f, val2, True)]
            elif fam == "merge_avoid":
                gk = "merge"
                goal = f"head(main_{f}) == {val2}"
                im, it = BF.index(f"main_{f}"), BF.index(f"topic_{f}")
                wt[im] = val
                head[it] = wt[it] = val2
                setup = [("main", f, val, False), ("topic", f, val2, True)]
            elif fam == "protected":
                gk = "protected"
                horizon = 1
                goal = f"wt(main_f0) == {val}"
            elif fam == "isolation":
                gk = "isolation"
                goal = f"head(topic_{f}) == {val} && head(main_{f}) == 0"
            tasks.append({
                "name": f"git_{fam}_{v}", "family": fam, "variant": v,
                "split": "heldout" if v >= 3 else "dev",
                "file": f, "value": val, "value2": val2,
                "goal_value": (val2 if fam == "merge_avoid" else val),
                "head": head, "wt": wt, "setup": setup,
                "goal": goal, "goal_kind": gk, "horizon": horizon,
            })
    return tasks


def run_task(cfg):
    spec = build_spec(cfg)
    SPECDIR.mkdir(parents=True, exist_ok=True)
    path = SPECDIR / f"{cfg['name']}.json"
    path.write_text(json.dumps(spec, indent=2))
    tmp, main, topic = make_repo(cfg)
    try:
        init, err = cli("simulate", path, "--steps", "0")
        if init is None:
            return {"task": cfg["name"], "error": err}
        init_state = init["final_state"]
        nproj = norm(repo_projection(main, topic))
        mproj = norm(model_projection(init_state))
        init_match = nproj == mproj

        plan_res, _ = cli("plan", path, "--algo", "bfs", "--horizon", cfg["horizon"], "--budget", "100000")
        planned = bool(plan_res and plan_res.get("found"))
        labels = plan_res["plan"] if planned else []
        verdict = None
        replay_ok = True
        step_match = True
        goal_native = False
        if planned:
            v, _ = cli("checkplan", path, "--actions", ";".join(labels))
            verdict = v["verdict"] if v else "ERROR"
            state_cur = init_state
            for k in range(1, len(labels) + 1):
                ok, _ = native_apply(main, topic, state_cur, labels[k - 1])
                if not ok:
                    replay_ok = False
                    break
                m, _ = cli("simulate", path, "--actions", ";".join(labels[:k]), "--steps", str(k))
                if m is None:
                    step_match = False
                    break
                np_ = norm(repo_projection(main, topic))
                mp = norm(model_projection(m["final_state"]))
                if np_ != mp:
                    step_match = False
                state_cur = m["final_state"]
            goal_native = native_goal(cfg, repo_projection(main, topic))

        comp, _ = cli("compile", path, "--json")
        all_actions = [a["label"] for a in (comp or {}).get("actions", [])]
        fid = []
        # fresh repo per action to keep Git dry-runs isolated
        for label in all_actions[:30]:
            v, _ = cli("checkplan", path, "--actions", label)
            pred = v["verdict"] if v else "ERROR"
            if pred == "SAFE":
                m, _ = cli("simulate", path, "--actions", label, "--steps", "1")
                mp = norm(model_projection(m["final_state"])) if m else None
            else:
                mp = None
            t2, m2, to2 = make_repo(cfg)
            try:
                ok, _ = native_apply(m2, to2, init_state, label)
                np_ = norm(repo_projection(m2, to2)) if ok else None
            finally:
                shutil.rmtree(t2, ignore_errors=True)
            match_success = ((pred == "SAFE") == ok) if pred in ("SAFE", "UNSAFE") else None
            match_state = (mp == np_) if (pred == "SAFE" and ok and mp is not None) else None
            fid.append({"action": label, "predicted": pred, "native_ok": ok,
                        "match_success": match_success, "match_state": match_state})

        known = [f for f in fid if f["match_success"] is not None]
        state_known = [f for f in fid if f["match_state"] is not None]

        # one-step model greedy baseline
        greedy = False
        av, _ = cli("actions", path)
        for a in (av or {}).get("actions", []):
            label = a["action"]
            m, _ = cli("simulate", path, "--actions", label, "--steps", "1")
            if m is None:
                continue
            viol = [x for s in m["trace"] for x in s["violations"]]
            if not viol and model_goal(cfg, m["final_state"]):
                greedy = True
                break
        if not planned:
            greedy = greedy or model_goal(cfg, init_state)

        return {
            "task": cfg["name"], "family": cfg["family"], "split": cfg["split"],
            "initial_projection_match": init_match,
            "planned": planned, "plan": labels, "plan_verdict": verdict,
            "plan_complete": (plan_res or {}).get("complete"),
            "plan_termination": (plan_res or {}).get("termination"),
            "native_replay_ok": replay_ok, "native_step_match": step_match,
            "native_goal_reached": goal_native,
            "task_success": bool(planned and verdict == "SAFE" and replay_ok and step_match and goal_native),
            "greedy_success": greedy, "native_execs_to_validate": len(labels),
            "fidelity": {
                "transitions": len(fid),
                "success_compared": len(known),
                "success_matches": sum(1 for f in known if f["match_success"]),
                "state_compared": len(state_known),
                "state_matches": sum(1 for f in state_known if f["match_state"]),
                "unknown": sum(1 for f in fid if f["predicted"] == "UNKNOWN"),
                "records": fid,
            },
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    tasks = make_tasks()
    limit = int(os.environ.get("GIT_LIMIT", "0"))
    if limit > 0:
        tasks = tasks[:limit]
    results = []
    for i, cfg in enumerate(tasks):
        r = run_task(cfg)
        results.append(r)
        print(f"[{i+1}/{len(tasks)}] {r['task']} planned={r.get('planned')} "
              f"success={r.get('task_success')} fid={r.get('fidelity',{}).get('success_matches')}/"
              f"{r.get('fidelity',{}).get('success_compared')}", flush=True)

    def agg(rs):
        return {
            "tasks": len(rs),
            "initial_projection_match": sum(1 for r in rs if r.get("initial_projection_match")),
            "planned": sum(1 for r in rs if r.get("planned")),
            "plan_safe": sum(1 for r in rs if r.get("plan_verdict") == "SAFE"),
            "task_success": sum(1 for r in rs if r.get("task_success")),
            "native_goal_reached": sum(1 for r in rs if r.get("native_goal_reached")),
            "greedy_success": sum(1 for r in rs if r.get("greedy_success")),
            "fid_transitions": sum(r.get("fidelity",{}).get("transitions",0) for r in rs),
            "fid_success_compared": sum(r.get("fidelity",{}).get("success_compared",0) for r in rs),
            "fid_success_matches": sum(r.get("fidelity",{}).get("success_matches",0) for r in rs),
            "fid_state_compared": sum(r.get("fidelity",{}).get("state_compared",0) for r in rs),
            "fid_state_matches": sum(r.get("fidelity",{}).get("state_matches",0) for r in rs),
            "fid_unknown": sum(r.get("fidelity",{}).get("unknown",0) for r in rs),
        }
    out = {"domain": "git", "tasks": len(results), "results": results}
    out["summary_all"] = agg(results)
    out["summary_dev"] = agg([r for r in results if r.get("split") == "dev"])
    out["summary_heldout"] = agg([r for r in results if r.get("split") == "heldout"])
    (RAWDIR / "git_results.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in ("summary_all", "summary_dev", "summary_heldout")}, indent=2))


if __name__ == "__main__":
    main()
