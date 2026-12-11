"""Minimal action-model learning experiment (Phase 1.4).

Compares:
  D  deterministic schema extraction (the SQLite importer)   [already 100%]
  C1 simple unconditional differencing (learn label -> delta, ignore guards)
  C2 conservative exact (state, action) memorisation
No learned model is retained; this script only produces evidence.
"""
import json
import sqlite3
from pathlib import Path

import sqlite_world as sw

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
OUT = ROOT / "reports/phase1/raw"


def db_at(cfg, prefix):
    conn = sw.make_db(cfg)
    state = sw.cli("simulate", sw.SPECDIR / f"{cfg['name']}.json", "--steps", "0")[0]["final_state"]
    for label in prefix:
        ok, _ = sw.native_apply(conn, state, label)
        if not ok:
            raise RuntimeError(f"prefix action failed: {label}")
        m, _ = sw.cli("simulate", sw.SPECDIR / f"{cfg['name']}.json",
                      "--actions", ";".join(prefix), "--steps", str(len(prefix)))
        state = m["final_state"]
    return conn, state


def collect():
    cfg = sw.make_tasks()[0]
    prefixes = [
        [],
        [f"insert_dept(d{cfg['nd']},{cfg['new_d_id']},eng)"],
        ["delete_emp(e0)"],
        ["update_emp_dept(e2,0)"],
    ]
    comp, _ = sw.cli("compile", sw.SPECDIR / f"{cfg['name']}.json", "--json")
    actions = [a["label"] for a in comp["actions"]][:70]
    rows = []
    for si, prefix in enumerate(prefixes):
        spec = sw.SPECDIR / f"{cfg['name']}.json"
        conn, state = db_at(cfg, prefix)
        before = sw.norm_proj(sw.projection(conn))
        for label in actions:
            v, _ = sw.cli("checkplan", spec, "--actions", ";".join(prefix + [label]))
            pred = v["verdict"] if v else "ERROR"
            model_after = None
            if pred == "SAFE":
                m, _ = sw.cli("simulate", spec, "--actions", ";".join(prefix + [label]),
                              "--steps", str(len(prefix) + 1))
                if m:
                    model_after = sw.norm_proj(sw.model_projection(m["final_state"]))
            nok, nproj, nerr = sw.native_dryrun(conn, state, label)
            rows.append({
                "state": si,
                "before": before,
                "action": label,
                "op": sw.parse_label(label)[0],
                "native_ok": nok,
                "native_after": sw.norm_proj(nproj) if nproj else None,
                "model_pred": pred,
                "model_after": model_after,
                "native_error": nerr,
            })
        conn.close()
    return rows


def metrics(rows, pred_fn):
    cov = succ_ok = succ_n = state_ok = state_n = 0
    wrong_success = 0
    for r in rows:
        p = pred_fn(r)
        if p is None:
            continue
        cov += 1
        ps, pa = p
        if ps == r["native_ok"]:
            succ_ok += 1
        else:
            wrong_success += 1
        succ_n += 1
        if ps and r["native_ok"]:
            state_n += 1
            if pa == r["native_after"]:
                state_ok += 1
    return {
        "coverage": cov / max(len(rows), 1),
        "success_accuracy_on_covered": succ_ok / max(succ_n, 1),
        "state_accuracy_on_success": state_ok / max(state_n, 1),
        "wrong_success_predictions": wrong_success,
        "covered": cov,
        "total": len(rows),
    }


def main():
    rows = collect()
    train = [r for r in rows if r["state"] in (0, 1)]
    test = [r for r in rows if r["state"] in (2, 3)]

    # Baseline D: deterministic importer (model prediction)
    base = metrics(test, lambda r: (r["model_pred"] == "SAFE", r["model_after"])
                   if r["model_pred"] in ("SAFE", "UNSAFE") else None)

    # C1: unconditional differencing keyed by exact label (ignores state guards)
    deltas = {}
    from collections import defaultdict
    agg = defaultdict(list)
    for r in train:
        agg[r["action"]].append((r["native_ok"], r["before"], r["native_after"]))
    for label, obs in agg.items():
        ok_obs = [o for o in obs if o[0] and o[2] is not None]
        ok = len(ok_obs) * 2 >= len(obs)
        src = ok_obs[0] if ok_obs else obs[0]
        deltas[label] = (ok, src[1], src[2] if ok else None)

    def diff_pred(r):
        d = deltas.get(r["action"])
        if d is None:
            return None
        ok, before, after = d
        if not ok:
            return (False, None)
        # apply the observed before->after row delta to the current before
        db, de, eb = before["dept"], before["emp"], after
        da, ea = after["dept"], after["emp"]
        cur_d, cur_e = r["before"]["dept"], r["before"]["emp"]
        # compute per-row delta by key
        bmap = {x[0]: x for x in db}
        amap = {x[0]: x for x in da}
        changed_d = {k: v for k, v in amap.items() if bmap.get(k) != v}
        removed_d = set(bmap) - set(amap)
        bmpe = {x[0]: x for x in de}
        ampe = {x[0]: x for x in ea}
        changed_e = {k: v for k, v in ampe.items() if bmpe.get(k) != v}
        removed_e = set(bmpe) - set(ampe)
        nd = []
        for row in cur_d:
            if row[0] in removed_d:
                continue
            nd.append(changed_d.get(row[0], row))
        have = {x[0] for x in nd}
        for k, v in changed_d.items():
            if k not in have:
                nd.append(v)
        ne_ = []
        for row in cur_e:
            if row[0] in removed_e:
                continue
            ne_.append(changed_e.get(row[0], row))
        have = {x[0] for x in ne_}
        for k, v in changed_e.items():
            if k not in have:
                ne_.append(v)
        return (True, {"dept": sorted(nd), "emp": sorted(ne_)})

    c1 = metrics(test, diff_pred)

    # C2: conservative exact (state, action) memorisation
    seen = {(json.dumps(r["before"], sort_keys=True), r["action"]): (r["native_ok"], r["native_after"])
            for r in train}
    c2 = metrics(test, lambda r: seen.get((json.dumps(r["before"], sort_keys=True), r["action"])))

    out = {
        "transitions": len(rows),
        "train": len(train),
        "test": len(test),
        "baseline_deterministic_importer": base,
        "c1_simple_differencing": c1,
        "c2_conservative_exact": c2,
        "records": rows,
    }
    (OUT / "action_learning.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in (
        "transitions", "train", "test", "baseline_deterministic_importer",
        "c1_simple_differencing", "c2_conservative_exact")}, indent=2))


if __name__ == "__main__":
    main()
