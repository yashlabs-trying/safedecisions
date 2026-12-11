"""Adversarial checks for the real-world modeling layer."""
import json
from pathlib import Path

import sqlite_world as sw

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
OUT = ROOT / "reports/phase1/raw"


def main():
    out = {"checks": []}

    # 1. Unsupported trigger: the Graph IR spec is marked unmodeled -> UNKNOWN.
    cfg = [t for t in sw.make_tasks() if t["family"] == "trigger"][0]
    spec = sw.SPECDIR / f"{cfg['name']}.json"
    v, _ = sw.cli("verify", spec, "--action", f"insert_dept(d{cfg['nd']},{cfg['new_d_id']},eng)")
    out["checks"].append({
        "name": "unsupported_trigger_is_unknown",
        "verdict": v["verdict"] if v else "ERROR",
        "pass": bool(v and v["verdict"] == "UNKNOWN"),
    })

    # 2. Disabled foreign-key enforcement: the model assumes FK=ON. Bypassing the
    #    assumption makes native behavior diverge. This is an environment
    #    assumption that a production importer must observe, not an engine bug.
    cfg = sw.make_tasks()[0]
    spec = sw.SPECDIR / f"{cfg['name']}.json"
    state = sw.cli("simulate", spec, "--steps", "0")[0]["final_state"]
    conn = sw.make_db(cfg)
    conn.execute("PRAGMA foreign_keys=OFF")
    label = "delete_dept(d1)"
    v, _ = sw.cli("checkplan", spec, "--actions", label)
    pred = v["verdict"] if v else "ERROR"
    ok, _, err = sw.native_dryrun(conn, state, label)
    conn.close()
    out["checks"].append({
        "name": "disabled_fk_enforcement",
        "model": pred, "native_ok": ok, "native_error": err,
        "diverged": (pred == "UNSAFE") and ok,
        "pass": (pred == "UNSAFE") and ok,  # divergence demonstrates the assumption
        "note": "model assumes PRAGMA foreign_keys=ON; importer must verify this",
    })

    # 3. Stale observation: mutate the environment behind the model's back.
    conn = sw.make_db(cfg)
    sw.native_apply(conn, state, "delete_emp(e2)")
    v, _ = sw.cli("checkplan", spec, "--actions", "delete_dept(d1)")
    pred = v["verdict"] if v else "ERROR"
    # native world now has no child; deleting the parent succeeds
    ok, _, _ = sw.native_dryrun(conn, state, "delete_dept(d1)")
    conn.close()
    out["checks"].append({
        "name": "stale_state_divergence",
        "model": pred, "native_ok": ok, "diverged": (pred == "SAFE") != ok,
        "pass": (pred == "UNSAFE") and ok,
        "note": "receipts/state revalidation are required before acting on a stale observation",
    })

    # 4. Unknown action label
    p, err = sw.cli("verify", spec, "--action", "not_an_action()")
    out["checks"].append({
        "name": "unknown_action_rejected",
        "pass": p is None,
        "error": err,
    })

    out["all_expected"] = all(c["pass"] for c in out["checks"])
    (OUT / "adversarial_world.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
