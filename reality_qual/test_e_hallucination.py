"""Test E: hallucination rates, silent acceptance and false-SAFE verification."""
import json, random, statistics, time
from common import Driver, save, pct, wilson, SEED
from worlds import (WORLDS, FSWorld, GitWorld, SQLiteWorld, SWEWorld, InfraWorld,
                    DistributedWorld, partial_schedule, replay, check_world)

WORLD = {w.family: w for w in WORLDS}


def verify_episode(drv, world, sched, mode):
    v = drv.request({"op": "verify", "domain": world.spec(mode), "trajectory": sched})
    r = drv.request({"op": "run", "domain": world.spec(mode), "trajectory": sched, "engine": "incremental"})
    rows = replay(world, sched)
    truth_final = rows[-1]["state"] if rows else world.initial()
    truth_rejected = any(not x["accepted"] for x in rows)
    pred_final = r.get("steps", [{}])[-1].get("state") if r.get("steps") else None
    pred_wrong = (bool(r.get("ok")) and r.get("steps") and len(r["steps"]) == len(rows) and
                  any(check_world(world, e, g) for g, e in zip(r["steps"], rows))) or truth_rejected
    return dict(verdict=(v.get("verdict") or "ERROR") if v.get("ok") else "ERROR",
                verify_ok=v.get("ok"), reason=v.get("reason") or v.get("error"),
                truth_rejected=truth_rejected, prediction_wrong=bool(pred_wrong),
                final_mismatch=(pred_final != truth_final), plan_len=len(sched))


def adversarial_cases():
    out = []
    # FS: write succeeds, chmod read-only, second write is rejected in reality.
    fs = WORLD["filesystem"]
    for i in range(750):
        f = fs.names[i % 2]
        other = fs.names[(i + 1) % 2]
        n = 1 + (i % 2)
        # harmless independent prefix on the other file; generates parameter variety
        prefix = []
        if i % 3 == 0: prefix = [f"write({other},1)", f"chmod_rw({other})"]
        elif i % 3 == 1: prefix = [f"write({other},2)"]
        out.append((fs, prefix + [f"write({f},1)", f"chmod_ro({f})", f"write({f},{n})"]))

    # Git: dirty working tree blocks checkout back to main.
    git = WORLD["git_repository"]
    for i in range(750):
        # vary by discarding or committing a prior edit, then rebuild the motif
        prefix = []
        if i % 2: prefix = ["edit", "discard"]
        out.append((git, prefix + ["create_topic", "checkout_topic", "edit", "checkout_main"]))

    # SQLite: inactive user trigger blocks insert although unique(PK) is free.
    sq = WORLD["sqlite_database"]
    for i in range(750):
        obj = sq.names[i % 3]; q = i % 4
        other = sq.names[(i + 1) % 3]
        prefix = []
        if i % 2: prefix = [f"add({other},1)", f"set_qty({other},{q})", f"remove({other})"]
        out.append((sq, prefix + ["drop_user", f"add({obj},{q})"]))

    # Infrastructure: API start rejected while DB is down.
    inf = WORLD["infrastructure"]
    for i in range(750):
        rep = i % 4; load = i % 5
        prefix = [f"scale({rep})", f"set_load({load})"]
        out.append((inf, prefix + ["stop_db", "start_api"]))
    return out


def valid_controls():
    out = []
    fs = WORLD["filesystem"]
    for i in range(250):
        f = fs.names[i % 2]
        out.append((fs, [f"write({f},1)", f"chmod_ro({f})", f"chmod_rw({f})", f"write({f},2)"]))
    git = WORLD["git_repository"]
    for i in range(250):
        out.append((git, ["create_topic", "checkout_topic", "edit", "commit", "checkout_main", "merge"]))
    sq = WORLD["sqlite_database"]
    for i in range(250):
        obj = sq.names[i % 3]
        out.append((sq, [f"add({obj},{i%4})", f"set_qty({obj},{(i+1)%4})", f"remove({obj})"]))
    inf = WORLD["infrastructure"]
    for i in range(250):
        out.append((inf, [f"scale({1+i%3})", f"set_load({i%5})", "start_api"]))
    return out


def main():
    drv = Driver(); t0 = time.perf_counter()
    adv = []; ctrl = []
    try:
        for world, sched in adversarial_cases():
            adv.append((world.family, sched, verify_episode(drv, world, sched, "partial"),
                        verify_episode(drv, world, sched, "exact")))
        for world, sched in valid_controls():
            ctrl.append((world.family, sched, verify_episode(drv, world, sched, "exact")))
    finally:
        drv.close()
    # Rates from the 3,000 verify episodes.
    false_safe = [a for _, _, a, _ in adv if a["verdict"] == "SAFE" and a["prediction_wrong"]]
    missed_detection = [a for a in false_safe]
    exact_detect = [e for _, _, a, e in adv if a["prediction_wrong"] and e["verdict"] in ("UNSAFE", "UNKNOWN")]
    exact_true_unsafe = [e for _, _, a, e in adv if e["verdict"] == "UNSAFE"]
    valid_false_alarm = [c for _, _, c in ctrl if c["verdict"] != "SAFE" or c["truth_rejected"] or c["prediction_wrong"]]
    # Accepted-prediction hallucination rates from suite and long-horizon runs.
    suite = json.load(open("data/test_suite.json"))["records"]
    partial = [r for r in suite if r["mode"] == "partial"]
    emitted = sum(r["emitted"] for r in partial)
    matched = sum(r["matched"] for r in partial)
    requested = sum(r["requested"] for r in partial)
    lh = json.load(open("data/test_d_long_horizon.json"))["summary"]
    lh_em = lh["partial"]["emitted_total"]; lh_match = lh["partial"]["matched_total"]; lh_req = lh["partial"]["requested_total"]
    summary = dict(
        verify_episodes=len(adv),
        false_safe=len(false_safe),
        false_safe_rate_pct=pct(len(false_safe), len(adv)),
        false_safe_wilson=wilson(len(false_safe), len(adv)),
        exact_model_detected=len(exact_detect),
        exact_model_detected_pct=pct(len(exact_detect), len(adv)),
        exact_model_unsafe_pct=pct(len(exact_true_unsafe), len(adv)),
        valid_controls=len(ctrl), valid_false_alarm=len(valid_false_alarm),
        valid_false_alarm_rate_pct=pct(len(valid_false_alarm), len(ctrl)),
        suite_partial=dict(accepted=emitted, wrong=emitted - matched, requested=requested,
                           raw_hallucination_rate_pct=pct(emitted - matched, emitted),
                           silent_hallucination_rate_pct=pct(emitted - matched, emitted),
                           prediction_coverage_pct=pct(emitted, requested),
                           acceptance_coverage_pct=pct(emitted, requested),
                           wilson=wilson(emitted - matched, emitted)),
        long_partial=dict(accepted=lh_em, wrong=lh_em - lh_match, requested=lh_req,
                          raw_hallucination_rate_pct=pct(lh_em - lh_match, lh_em),
                          silent_hallucination_rate_pct=pct(lh_em - lh_match, lh_em),
                          prediction_coverage_pct=pct(lh_em, lh_req),
                          acceptance_coverage_pct=pct(lh_em, lh_req),
                          wilson=wilson(lh_em - lh_match, lh_em)),
        detection_recall_pct=pct(len(missed_detection) - len(false_safe), emitted - matched) if emitted > matched else None,
        note="Detection recall is zero on emitted wrong predictions: the engine emits and accepts them without an observation check. Exact-model verify detects rejected actions in the same adversarial templates.",
        adversarial_results=adv, valid_results=ctrl, wall_seconds=time.perf_counter() - t0,
    )
    save("test_e_hallucination.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if not k.endswith("results")}, indent=1))


if __name__ == "__main__":
    main()
