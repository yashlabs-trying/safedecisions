"""State freshness fingerprints and drift classification (Phase 2).

Optional preparation/validation layer; the Rust engine never calls it.

Design:
* fingerprints cover only decision-relevant state (tables/files/branches/policy),
  not unrelated database tables or untracked files;
* sub-digests allow classifying drift as state / structural / semantic / policy;
* no timestamps or file sizes are used as freshness evidence.
"""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import sqlite_world as sw
import git_world as gw


def sha(obj):
    if isinstance(obj, (bytes, bytearray)):
        data = bytes(obj)
    else:
        data = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------- SQLite -----------------------------------

def sqlite_parts(conn, tables=("dept", "emp"), policy=None):
    tbl_in = ",".join("?" for _ in tables)
    schema_rows = list(conn.execute(
        f"SELECT type,name,tbl_name,sql FROM sqlite_master "
        f"WHERE tbl_name IN ({tbl_in}) AND type IN ('table','index') "
        f"ORDER BY type,name", tables))
    trigger_rows = list(conn.execute(
        f"SELECT name,tbl_name,sql FROM sqlite_master "
        f"WHERE tbl_name IN ({tbl_in}) AND type='trigger' ORDER BY name", tables))
    fk = int(conn.execute("PRAGMA foreign_keys").fetchone()[0])
    proj = sw.projection(conn)
    proj = {k: proj[k] for k in ("dept", "emp") if k in proj}
    pol = policy if policy is not None else {
        "fk_required": True,
        "triggers_allowed": False,
        "protected_tables": list(tables),
    }
    parts = {
        "schema": sha(schema_rows),
        "triggers": sha(trigger_rows),
        "fk": fk,
        "rows": sha(proj),
        "policy": sha(pol),
    }
    parts["overall"] = sha(parts)
    return parts


def sqlite_fp(conn, tables=("dept", "emp"), policy=None):
    return sqlite_parts(conn, tables, policy)


def classify_sqlite(old, new):
    if old["overall"] == new["overall"]:
        return "NONE"
    if old["policy"] != new["policy"] or old["fk"] != new["fk"]:
        return "semantic"
    if old["schema"] != new["schema"]:
        return "structural"
    if old["triggers"] != new["triggers"]:
        return "semantic"
    if old["rows"] != new["rows"]:
        return "state"
    return "state"


# ----------------------------------- Git ------------------------------------

def _git(cwd, *args):
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout


def git_fp(main, topic, branches=("main", "topic"), files=("f0", "f1", "f2"),
           protected=("main_f0",)):
    refs = {}
    index = {}
    worktree = {}
    for b, d in (("main", main), ("topic", topic)):
        rc, out = _git(d, "rev-parse", "HEAD")
        refs[b] = out.strip() if rc == 0 else None
        rc, out = _git(d, "ls-files", "-s", "--", *files)
        index[b] = sha(out)
        wt = {}
        for f in files:
            path = Path(d) / f
            wt[f] = file_sha(path) if path.exists() else None
        worktree[b] = wt
    policy = sha({"protected": sorted(protected)})
    parts = {
        "refs": sha(refs),
        "index": sha(index),
        "worktree": sha(worktree),
        "policy": policy,
    }
    parts["overall"] = sha(parts)
    return parts


def classify_git(old, new):
    if old["overall"] == new["overall"]:
        return "NONE"
    if old["policy"] != new["policy"]:
        return "policy"
    if old["refs"] != new["refs"]:
        return "state"
    if old["index"] != new["index"]:
        return "state"
    if old["worktree"] != new["worktree"]:
        return "state"
    return "state"


# --------------------------------- helpers ----------------------------------

def model_digest(spec_path):
    return file_sha(spec_path)


def engine_digest(binary):
    return file_sha(binary)
