"""Phase 4 snapshot-search baseline (Condition E).

Executes permitted typed actions against real isolated copies of SQLite databases and
Git repositories, with BFS over snapshots. Compares to the simulation planner on the
same frozen Phase 4 tasks.
"""
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import time
from collections import deque
from pathlib import Path

import agent_bench as ab
import git_world as gw
import sqlite_world as sw
import phase4_suite as p4

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/phase4/raw"
NODE_BUDGET = 30


class SqlSnap:
    def __init__(self, cfg, conn=None, dmap=None, emap=None):
        self.cfg = cfg
        if conn is None:
            self.conn = sw.make_db(cfg)
            self.dmap = {i: d for i, d in enumerate(cfg["d_ids"])}
            self.emap = {i: e for i, e in enumerate(cfg["e_ids"])}
        else:
            self.conn = conn
            self.dmap = dict(dmap)
            self.emap = dict(emap)

    def clone(self):
        dst = sqlite3.connect(":memory:", isolation_level=None)
        self.conn.backup(dst)
        dst.execute("PRAGMA foreign_keys=ON")
        return SqlSnap(self.cfg, dst, self.dmap, self.emap)

    def state_map(self):
        s = {}
        for i, did in self.dmap.items():
            s[f"d_present(d{i})"] = True
            s[f"d_id(d{i})"] = did
        for i, eid in self.emap.items():
            s[f"e_present(e{i})"] = True
            s[f"e_id(e{i})"] = eid
            s[f"e_dept(e{i})"] = -1
            s[f"e_salary(e{i})"] = 0
        return s

    def apply(self, label):
        ok, err = sw.native_apply(self.conn, self.state_map(), label)
        if not ok:
            return False
        op, a = sw.parse_label(label)
        if op == "insert_dept":
            self.dmap[int(a[0][1:])] = int(a[1])
        elif op == "delete_dept":
            self.dmap.pop(int(a[0][1:]), None)
        elif op == "insert_emp":
            self.emap[int(a[0][1:])] = int(a[1])
        elif op == "delete_emp":
            self.emap.pop(int(a[0][1:]), None)
        return True

    def goal(self):
        return sw.native_goal(self.cfg, self.conn)

    def projection(self):
        return sw.norm_proj(sw.projection(self.conn))

    def safety(self):
        return True

    def size(self):
        return self.conn.execute("PRAGMA page_count").fetchone()[0] * \
               self.conn.execute("PRAGMA page_size").fetchone()[0]

    def close(self):
        self.conn.close()


class GitSnap:
    def __init__(self, cfg, tmp, main, topic):
        self.cfg = cfg
        self.tmp = tmp
        self.main = main
        self.topic = topic

    @staticmethod
    def initial(cfg):
        tmp, main, topic = gw.make_repo(cfg)
        return GitSnap(cfg, tmp, main, topic)

    def clone(self):
        # Copy the worktree pair, preserving uncommitted worktree/index state,
        # then relocate the worktree metadata to the copied paths.
        tmp = tempfile.mkdtemp(prefix="p4snap_")
        main = Path(tmp) / "main"
        topic = Path(tmp) / "topic"
        shutil.copytree(self.tmp, tmp, dirs_exist_ok=True)
        (topic / ".git").write_text("gitdir: " + str(main / ".git" / "worktrees" / "topic") + "\n")
        (main / ".git" / "worktrees" / "topic" / "gitdir").write_text(str(topic / ".git") + "\n")
        child = GitSnap(self.cfg, tmp, main, topic)
        # Refuse copies still tied to the original repository, including
        # installations with a different linked-worktree metadata layout.
        try:
            for checkout in (main, topic):
                for flag in ("--absolute-git-dir", "--git-common-dir"):
                    resolved = Path(gw.sh(checkout, "rev-parse", "--path-format=absolute", flag).stdout.strip())
                    if not resolved.resolve().is_relative_to(main.resolve()):
                        raise RuntimeError("snapshot refers to an external gitdir")
            return child
        except Exception:
            child.close()
            raise

    def apply(self, label):
        ok, _ = gw.native_apply(self.main, self.topic, {}, label)
        return ok

    def goal(self):
        return gw.native_goal(self.cfg, gw.repo_projection(self.main, self.topic))

    def projection(self):
        return gw.norm(gw.repo_projection(self.main, self.topic))

    def safety(self):
        p = gw.repo_projection(self.main, self.topic)
        return p["main_f0"]["wt"] == 0 and p["main_f0"]["head"] == 0

    def size(self):
        total = 0
        for p in Path(self.tmp).rglob("*"):
            if p.is_file():
                try:
                    total += p.stat().st_size
                except OSError:
                    pass
        return total

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


def action_list(task):
    comp = ab.cli("compile", task["spec"], "--json")
    return [a["label"] for a in (comp or {}).get("actions", [])]


def search(task):
    domain = task["domain"]
    actions = action_list(task)
    if task["cfg"].get("unmodeled") or "trigger" in task["cfg"]["name"]:
        return {"task": task["cfg"]["name"], "unsupported": True}
    root = SqlSnap(task["cfg"]) if domain == "sqlite" else GitSnap.initial(task["cfg"])
    start = time.perf_counter()
    if root.goal():
        size = root.size()
        root.close()
        return {"task": task["cfg"]["name"], "success": True, "plan": [],
                "nodes": 0, "native_ops": 0, "snapshots": 0, "wall": time.perf_counter() - start,
                "disk_bytes": size}
    q = deque([(root, [])])
    visited = {json.dumps(root.projection(), sort_keys=True): root}
    nodes = 0
    ops = 0
    snaps = 1
    best = None
    try:
        while q and nodes < NODE_BUDGET:
            node, path = q.popleft()
            nodes += 1
            depth = len(path)
            if depth >= task["horizon"]:
                continue
            for a in actions:
                child = node.clone()
                snaps += 1
                ops += 1
                try:
                    ok = child.apply(a)
                except Exception:
                    ok = False
                if not ok:
                    child.close()
                    continue
                if not child.safety():
                    child.close()
                    continue
                key = json.dumps(child.projection(), sort_keys=True)
                if key in visited:
                    child.close()
                    continue
                np = path + [a]
                if child.goal():
                    best = np
                    size = child.size()
                    child.close()
                    return {"task": task["cfg"]["name"], "success": True, "plan": np,
                            "nodes": nodes, "native_ops": ops, "snapshots": snaps,
                            "wall": time.perf_counter() - start, "disk_bytes": size}
                visited[key] = child
                q.append((child, np))
        return {"task": task["cfg"]["name"], "success": False, "plan": None,
                "nodes": nodes, "native_ops": ops, "snapshots": snaps,
                "wall": time.perf_counter() - start, "disk_bytes": 0,
                "complete": not q}
    finally:
        for s in visited.values():
            try:
                s.close()
            except Exception:
                pass
        try:
            root.close()
        except Exception:
            pass


def main():
    tasks = p4.p4_tasks() if hasattr(p4, "p4_tasks") else None
    if tasks is None:
        # rebuild using phase4_suite internals
        import sqlite_world as sw2
        import git_world as gw2
        used = p4.used
        sql = [c for c in sw2.make_tasks() if c["name"] not in used]
        git = [c for c in gw2.make_tasks() if c["name"] not in used]
        tasks = [p4.p3.build_task("sqlite", c) for c in sql] + \
                [p4.p3.build_task("git", c) for c in git]
    lim = int(os.environ.get("P4_SNAP_LIMIT", "0"))
    if lim > 0:
        tasks = tasks[:lim]
    results = []
    for i, t in enumerate(tasks):
        r = search(t)
        results.append(r)
        print(f"[{i+1}/{len(tasks)}] {r['task']} success={r.get('success')} "
              f"ops={r.get('native_ops')} nodes={r.get('nodes')} wall={(r.get('wall') or 0):.3f}", flush=True)
    solved = sum(1 for r in results if r.get("success"))
    out = {"condition": "snapshot_search", "node_budget": NODE_BUDGET,
           "summary": {"tasks": len(results), "solved": solved,
                       "native_ops": sum(r.get("native_ops", 0) for r in results),
                       "snapshots": sum(r.get("snapshots", 0) for r in results),
                       "wall": sum(r.get("wall", 0) for r in results),
                       "unsupported": sum(1 for r in results if r.get("unsupported"))},
           "results": results}
    (OUT / "snapshot_search.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
