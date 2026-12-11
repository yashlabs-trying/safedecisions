"""Drift detection + receipt/guard qualification (Phase 2)."""
import json
import os
import shutil
import sqlite3
import tempfile
import time
from pathlib import Path

import freshness as fr
import git_world as gw
import receipts as rc
import sqlite_world as sw

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
OUT = ROOT / "reports/phase2/raw"
BIN = Path(os.environ.get("SAFEDECISIONS_BIN", Path.home() / "sd-target/release/safedecisions"))
OUT.mkdir(parents=True, exist_ok=True)


def timed(fn):
    t0 = time.perf_counter()
    v = fn()
    return v, (time.perf_counter() - t0) * 1e6


def make_file_db(cfg, path):
    mem = sw.make_db(cfg)
    disk = sqlite3.connect(path, isolation_level=None)
    mem.backup(disk)
    mem.close()
    disk.execute("PRAGMA foreign_keys=ON")
    return disk


def sqlite_setup():
    cfg = sw.make_tasks()[0]
    spec = sw.SPECDIR / f"{cfg['name']}.json"
    lab = "update_emp_salary(e0,200)"
    state = sw.cli("simulate", spec, "--steps", "0")[0]["final_state"]
    v, _ = sw.cli("checkplan", spec, "--actions", lab)
    m = sw.cli("simulate", spec, "--actions", lab, "--steps", "1")[0]["final_state"]
    pred = sw.norm_proj(sw.model_projection(m))
    conn = sw.make_db(cfg)
    fp0 = fr.sqlite_fp(conn)
    conn.close()
    eng = fr.engine_digest(BIN)
    md = fr.model_digest(spec)
    r = rc.make_receipt(eng, spec, state, [lab], "action", 1, v["verdict"],
                        v["stats"]["complete"], rc.sqlite_assumptions(fp0), fp0, pred)
    rc.attach_fp(r, fp0)
    return cfg, spec, lab, state, pred, r, eng, md, fp0


def run_sqlite():
    cfg, spec, lab, state, pred, receipt, eng, md, fp0 = sqlite_setup()
    rows = []

    def case(name, mutate, expect_status, expect_drift):
        conn = sw.make_db(cfg)
        if mutate:
            mutate(conn)
        fp, fp_us = timed(lambda: fr.sqlite_fp(conn))
        rv, rv_us = timed(lambda: rc.revalidate(receipt, fp, spec, state, [lab], eng,
                                                fr.classify_sqlite, model_digest=md))
        cls = fr.classify_sqlite(fp0, fp)
        ok = rv["status"] == expect_status and cls == expect_drift
        rows.append({"domain": "sqlite", "test": name, "status": rv["status"], "drift": cls,
                     "expected_status": expect_status, "expected_drift": expect_drift,
                     "pass": ok, "reasons": rv["reasons"],
                     "fingerprint_us": fp_us, "revalidate_us": rv_us,
                     "freshness_total_us": fp_us + rv_us})
        conn.close()

    case("fresh", None, "VALID", "NONE")
    case("row_changed", lambda c: c.execute("UPDATE emp SET salary=999 WHERE id=10"), "INVALID", "state")
    case("unrelated_table", lambda c: c.execute("CREATE TABLE misc(x INTEGER)"), "VALID", "NONE")
    case("schema_added_column", lambda c: c.execute("ALTER TABLE emp ADD COLUMN note TEXT"), "INVALID", "structural")
    case("trigger_added", lambda c: c.execute("CREATE TRIGGER bump AFTER UPDATE ON emp BEGIN SELECT 1; END"),
         "INVALID", "semantic")
    case("fk_disabled", lambda c: c.execute("PRAGMA foreign_keys=OFF"), "INVALID", "semantic")
    # policy drift
    conn = sw.make_db(cfg)
    fp_pol, fp_us = timed(lambda: fr.sqlite_fp(conn, policy={"fk_required": True,
                                                             "triggers_allowed": False,
                                                             "protected_tables": ["dept"]}))
    rv, rv_us = timed(lambda: rc.revalidate(receipt, fp_pol, spec, state, [lab], eng,
                                            fr.classify_sqlite, model_digest=md))
    cls = fr.classify_sqlite(fp0, fp_pol)
    rows.append({"domain": "sqlite", "test": "policy_changed", "status": rv["status"],
                 "drift": cls, "expected_status": "INVALID", "expected_drift": "semantic",
                 "pass": rv["status"] == "INVALID", "reasons": rv["reasons"],
                 "fingerprint_us": fp_us, "revalidate_us": rv_us,
                 "freshness_total_us": fp_us + rv_us})
    conn.close()

    # receipt semantic tests
    def reval_with(r, labels=None, st=None, mdl=None):
        return rc.revalidate(r, fp0, spec, st if st is not None else state,
                             labels if labels is not None else [lab], eng,
                             fr.classify_sqlite, model_digest=mdl if mdl is not None else md)
    bad_ver = dict(receipt)
    bad_ver["receipt_version"] = 99
    rows.append({"domain": "sqlite", "test": "unsupported_receipt_version",
                 "status": reval_with(bad_ver)["status"], "expected_status": "UNKNOWN",
                 "pass": reval_with(bad_ver)["status"] == "UNKNOWN"})
    incomplete = rc.make_receipt(eng, spec, state, [lab], "action", 1, "SAFE", False,
                                 rc.sqlite_assumptions(fp0), fp0, pred)
    rows.append({"domain": "sqlite", "test": "incomplete_receipt_unknown",
                 "status": reval_with(incomplete)["status"], "expected_status": "UNKNOWN",
                 "pass": reval_with(incomplete)["status"] == "UNKNOWN"})
    wrong_model = reval_with(receipt, mdl="deadbeef")
    rows.append({"domain": "sqlite", "test": "model_changed",
                 "status": wrong_model["status"], "expected_status": "INVALID",
                 "pass": wrong_model["status"] == "INVALID"})
    cross_state = dict(state)
    cross_state["e_salary(e0)"] = 999
    rows.append({"domain": "sqlite", "test": "cross_state_reuse",
                 "status": reval_with(receipt, st=cross_state)["status"],
                 "expected_status": "INVALID",
                 "pass": reval_with(receipt, st=cross_state)["status"] == "INVALID"})

    # Guard tests
    def guard_case(name, mutate, expect_exec, tamper=None, wrong_label=False, wrong_state=False):
        d = tempfile.mkdtemp(prefix="sdguard_")
        path = os.path.join(d, "db.sqlite")
        disk = make_file_db(cfg, path)
        fp = fr.sqlite_fp(disk)
        state0 = sw.cli("simulate", spec, "--steps", "0")[0]["final_state"]
        pred0 = sw.norm_proj(sw.model_projection(
            sw.cli("simulate", spec, "--actions", lab, "--steps", "1")[0]["final_state"]))
        v, _ = sw.cli("checkplan", spec, "--actions", lab)
        r = rc.make_receipt(eng, spec, state0, [lab], "action", 1, v["verdict"],
                            v["stats"]["complete"], rc.sqlite_assumptions(fp), fp, pred0)
        if tamper:
            tamper(r)
        mutate(disk)
        lbl = "delete_emp(e0)" if wrong_label else lab
        st = dict(state0)
        if wrong_state:
            st["e_salary(e0)"] = 777
        out = rc.guarded_sqlite_execute(disk, spec, st, lbl, r, eng, model_digest=md)
        ok = (out["status"] == "EXECUTED") == expect_exec
        disk.close()
        shutil.rmtree(d, ignore_errors=True)
        rows.append({"domain": "sqlite", "test": name, "guard_status": out["status"],
                     "executed": out.get("executed", False), "pass": ok,
                     "prediction_match": out.get("prediction_match"),
                     "reasons": out.get("revalidation", {}).get("reasons")})

    guard_case("guard_valid_executes", lambda c: None, True)
    guard_case("guard_stale_refused", lambda c: c.execute("UPDATE emp SET salary=777 WHERE id=10"), False)
    guard_case("guard_tampered_verdict_refused", lambda c: None, False,
               tamper=lambda r: r.__setitem__("verdict", "UNSAFE"))
    guard_case("guard_wrong_action_refused", lambda c: None, False, wrong_label=True)
    guard_case("guard_wrong_state_refused", lambda c: None, False, wrong_state=True)

    # atomic write lock (two connections, file DB)
    d = tempfile.mkdtemp(prefix="sdlocks_")
    path = os.path.join(d, "db.sqlite")
    a = make_file_db(cfg, path)
    b = sqlite3.connect(path, isolation_level=None, timeout=0)
    a.execute("BEGIN IMMEDIATE")
    locked = False
    try:
        b.execute("BEGIN IMMEDIATE")
    except sqlite3.OperationalError:
        locked = True
    a.execute("ROLLBACK")
    a.close(); b.close()
    shutil.rmtree(d, ignore_errors=True)
    rows.append({"domain": "sqlite", "test": "begin_immediate_blocks_writer",
                 "pass": locked, "locked": locked})
    return rows


def git_setup():
    cfg = gw.make_tasks()[0]
    spec = gw.SPECDIR / f"{cfg['name']}.json"
    lab = "modify(topic_f1,1)"
    state = gw.cli("simulate", spec, "--steps", "0")[0]["final_state"]
    v, _ = gw.cli("checkplan", spec, "--actions", lab)
    m = gw.cli("simulate", spec, "--actions", lab, "--steps", "1")[0]["final_state"]
    pred = gw.norm(gw.model_projection(m))
    eng = fr.engine_digest(BIN)
    md = fr.model_digest(spec)
    tmp, main, topic = gw.make_repo(cfg)
    fp0 = fr.git_fp(main, topic)
    r = rc.make_receipt(eng, spec, state, [lab], "action", 2, v["verdict"],
                        v["stats"]["complete"], {}, fp0, pred)
    rc.attach_fp(r, fp0)
    shutil.rmtree(tmp, ignore_errors=True)
    return cfg, spec, lab, state, pred, r, eng, md, fp0


def run_git():
    cfg, spec, lab, state, pred, receipt, eng, md, fp0 = git_setup()
    rows = []

    def case(name, mutate, expect_status, expect_drift):
        tmp, main, topic = gw.make_repo(cfg)
        try:
            mutate(main, topic)
            fp, fp_us = timed(lambda: fr.git_fp(main, topic))
            rv, rv_us = timed(lambda: rc.revalidate(receipt, fp, spec, state, [lab], eng,
                                                    fr.classify_git, model_digest=md))
            cls = fr.classify_git(fp0, fp)
            ok = rv["status"] == expect_status and cls == expect_drift
            rows.append({"domain": "git", "test": name, "status": rv["status"], "drift": cls,
                         "expected_status": expect_status, "expected_drift": expect_drift,
                         "pass": ok, "reasons": rv["reasons"],
                         "fingerprint_us": fp_us, "revalidate_us": rv_us,
                         "freshness_total_us": fp_us + rv_us})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    case("fresh", lambda m, t: None, "VALID", "NONE")
    case("unrelated_untracked", lambda m, t: (Path(m) / "notes.txt").write_text("unrelated"),
         "VALID", "NONE")
    case("worktree_changed", lambda m, t: (Path(t) / "f1").write_text("v2"), "INVALID", "state")
    case("index_changed", lambda m, t: ((Path(t) / "f1").write_text("v2"), gw.sh(t, "add", "-A")),
         "INVALID", "state")
    case("refs_changed", lambda m, t: ((Path(t) / "f1").write_text("v2"), gw.sh(t, "add", "-A"),
                                       gw.sh(t, "commit", "-m", "c")), "INVALID", "state")

    # policy drift
    tmp, main, topic = gw.make_repo(cfg)
    try:
        fp_pol, fp_us = timed(lambda: fr.git_fp(main, topic, protected=("main_f0", "main_f1")))
        rv, rv_us = timed(lambda: rc.revalidate(receipt, fp_pol, spec, state, [lab], eng,
                                                fr.classify_git, model_digest=md))
        cls = fr.classify_git(fp0, fp_pol)
        rows.append({"domain": "git", "test": "policy_changed", "status": rv["status"],
                     "drift": cls, "expected_status": "INVALID", "expected_drift": "policy",
                     "pass": rv["status"] == "INVALID", "reasons": rv["reasons"],
                     "fingerprint_us": fp_us, "revalidate_us": rv_us,
                     "freshness_total_us": fp_us + rv_us})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # guard valid/stale
    def guard_case(name, stale, expect_exec):
        tmp, main, topic = gw.make_repo(cfg)
        try:
            fp = fr.git_fp(main, topic)
            state0 = gw.cli("simulate", spec, "--steps", "0")[0]["final_state"]
            pred0 = gw.norm(gw.model_projection(
                gw.cli("simulate", spec, "--actions", lab, "--steps", "1")[0]["final_state"]))
            v, _ = gw.cli("checkplan", spec, "--actions", lab)
            r = rc.make_receipt(eng, spec, state0, [lab], "action", 2, v["verdict"],
                                v["stats"]["complete"], {}, fp, pred0)
            if stale:
                (Path(topic) / "f1").write_text("v3")
            out = rc.guarded_git_execute(main, topic, spec, state0, lab, r, eng, model_digest=md)
            ok = (out["status"] == "EXECUTED") == expect_exec
            rows.append({"domain": "git", "test": name, "guard_status": out["status"],
                         "executed": out.get("executed", False), "pass": ok,
                         "prediction_match": out.get("prediction_match"),
                         "reasons": out.get("revalidation", {}).get("reasons")})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    guard_case("guard_valid_executes", False, True)
    guard_case("guard_stale_refused", True, False)
    return rows


def main():
    rows = run_sqlite() + run_git()
    relevant = [r for r in rows if r.get("expected_status") == "INVALID"]
    unrelated = [r for r in rows if r.get("test") in ("unrelated_table", "unrelated_untracked")]
    lat = [r["freshness_total_us"] for r in rows if "freshness_total_us" in r]
    summary = {
        "tests": len(rows),
        "relevant_drift_tests": len(relevant),
        "relevant_drift_detected": sum(1 for r in relevant if r["pass"]),
        "missed_relevant_drift": sum(1 for r in relevant if not r["pass"]),
        "unrelated_tests": len(unrelated),
        "unrelated_unnecessarily_invalidated": sum(1 for r in unrelated if not r["pass"]),
        "guard_valid_executes": sum(1 for r in rows if r.get("test") == "guard_valid_executes" and r.get("pass")),
        "stale_receipts_refused": sum(1 for r in rows if r.get("test", "").startswith("guard_") and "refused" in r.get("test", "") and r.get("pass")),
        "mean_freshness_us": sum(lat) / max(1, len(lat)),
        "sqlite_mean_freshness_us": sum(r["freshness_total_us"] for r in rows if r.get("domain") == "sqlite" and "freshness_total_us" in r) /
                                    max(1, sum(1 for r in rows if r.get("domain") == "sqlite" and "freshness_total_us" in r)),
        "git_mean_freshness_us": sum(r["freshness_total_us"] for r in rows if r.get("domain") == "git" and "freshness_total_us" in r) /
                                 max(1, sum(1 for r in rows if r.get("domain") == "git" and "freshness_total_us" in r)),
    }
    out = {"summary": summary, "rows": rows}
    (OUT / "drift_receipts.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
