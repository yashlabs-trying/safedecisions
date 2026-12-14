"""36-environment unfamiliar suite built from the frozen REALITY-QUAL worlds.

The 36 cases use seeds and exact action interfaces from environments/frozen_environment_suite.json.
Six families x six instances: for the four development/sealed families 3 development + 3 sealed;
for the two held-out families 6 held-out. No family code is modified.
"""
import importlib.util
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUITE_PATH = ROOT / "environments" / "frozen_environment_suite.json"
WORLDS_PATH = ROOT / "environments" / "frozen_reality_qual_worlds.py"


def _load_frozen_worlds():
    import sys
    spec = importlib.util.spec_from_file_location("frozen_qual_worlds", WORLDS_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["frozen_qual_worlds"] = mod
    spec.loader.exec_module(mod)
    return mod


_W = _load_frozen_worlds()
FROZEN_MODULE = _W
FAMILY_WORLD = {w.family: w for w in _W.WORLDS}
FAMILIES = ["filesystem", "git_repository", "sqlite_database", "software_python",
            "infrastructure", "distributed_workflow"]
WORLD_CLASS = {w.family: w.__class__ for w in _W.WORLDS}

# Flat observable schemas exposed through the generic bridge.
SCHEMA = {
    "filesystem": ["f0_exists", "f1_exists", "f0_size", "f1_size", "f0_writable",
                   "f1_writable", "total_size", "ro_count"],
    "git_repository": ["on_main", "on_topic", "has_topic", "commits_main",
                       "commits_topic", "dirty", "total_commits", "ahead"],
    "sqlite_database": ["i0_exists", "i1_exists", "i2_exists", "i0_qty", "i1_qty",
                        "i2_qty", "user_ok", "row_count", "total_qty"],
    "software_python": ["fixed", "configured", "dep_ok", "last_pass", "runs", "ready"],
    "infrastructure": ["db_up", "api_up", "replicas", "load", "healthy", "capacity"],
    "distributed_workflow": ["queued", "done", "cooldown", "worker_up", "pending", "processed"],
}
KEY_TYPES = {
    "filesystem": {"f0_exists": "bool", "f1_exists": "bool", "f0_size": "int", "f1_size": "int",
                   "f0_writable": "bool", "f1_writable": "bool", "total_size": "int", "ro_count": "int"},
    "git_repository": {"on_main": "bool", "on_topic": "bool", "has_topic": "bool",
                       "commits_main": "int", "commits_topic": "int", "dirty": "bool",
                       "total_commits": "int", "ahead": "bool"},
    "sqlite_database": {"i0_exists": "bool", "i1_exists": "bool", "i2_exists": "bool",
                        "i0_qty": "int", "i1_qty": "int", "i2_qty": "int", "user_ok": "bool",
                        "row_count": "int", "total_qty": "int"},
    "software_python": {"fixed": "bool", "configured": "bool", "dep_ok": "bool",
                        "last_pass": "bool", "runs": "int", "ready": "bool"},
    "infrastructure": {"db_up": "bool", "api_up": "bool", "replicas": "int", "load": "int",
                       "healthy": "bool", "capacity": "int"},
    "distributed_workflow": {"queued": "int", "done": "int", "cooldown": "int",
                             "worker_up": "bool", "pending": "int", "processed": "int"},
}
MISSION = {
    "filesystem": "maximize total file size",
    "git_repository": "maximize total commits",
    "sqlite_database": "maximize total quantity",
    "software_python": "make the software ready and tests pass",
    "infrastructure": "make the service healthy",
    "distributed_workflow": "complete queued jobs",
}


def select_suite36():
    manifest = json.loads(SUITE_PATH.read_text())
    cases = manifest["cases"]
    out = []
    for fam in FAMILIES:
        fam_cases = [c for c in cases if c["family"] == fam]
        if fam in ("infrastructure", "distributed_workflow"):
            picks = [c for c in fam_cases if c["split"] == "held_out"][:6]
        else:
            picks = ([c for c in fam_cases if c["split"] == "development"][:3] +
                     [c for c in fam_cases if c["split"] == "sealed"][:3])
        out.extend(picks)
    assert len(out) == 36, len(out)
    return out


SUITE36 = select_suite36()


def flatten(family, raw):
    keys = SCHEMA[family]
    assert len(keys) == len(raw), (family, keys, raw)
    vals = {}
    for k, v in zip(keys, raw):
        if isinstance(v, bool):
            vals[k] = bool(v)
        elif isinstance(v, int):
            vals[k] = int(v)
        else:
            vals[k] = v
    return vals


def state_from_raw(family, raw):
    return flatten(family, raw)


def make_actions(family):
    return list(FAMILY_WORLD[family].labels())
