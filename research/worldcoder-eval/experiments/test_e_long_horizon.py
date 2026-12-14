"""Test E - long-horizon fidelity of frozen WorldCoder world-model programs.

Six independent frozen worlds (REALITY-QUAL families) x 3 seeds x two arms:
- exact planted program (encodes every mechanism)
- partial planted program (omits one real mechanism, aligned with REALITY-QUAL partial IR)
Horizons 1, 10, 100, 1,000, 10,000 transitions.
Open-loop: model predicts next state from its own previous prediction (no observations).
Closed-loop: model predicts one step from the observed true state each step.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite36 import FAMILIES, FROZEN_MODULE, SCHEMA, KEY_TYPES, MISSION, make_actions, FAMILY_WORLD
from harness.common import save, save_trace, wilson, pct
from harness.planted_models import CORRECT, PARTIAL
from harness.sandbox import rollout_model, predict_queries

LONG_SEEDS = [20261225, 20261243, 20261261]
HORIZONS = [1, 10, 100, 1000, 10000]


def truth_rows(family, schedule):
    """Independent truth replay using frozen ground-truth world (raw vector authority)."""
    world = FAMILY_WORLD[family]
    rows = FROZEN_MODULE._replay_allow_reject(world, schedule)
    keys = SCHEMA[family]
    out = []
    for r in rows:
        raw = r["state"]
        flat = {k: (bool(v) if isinstance(v, bool) else int(v)) for k, v in zip(keys, raw)}
        out.append({"step": r["t"], "action": r["action"], "state": flat,
                    "reward": float(r["reward"]), "done": bool(r["terminated"]),
                    "accepted_action": r["accepted"]})
    return out


def eval_open_loop(family, code, initial_state, schedule, truth, timeout=120):
    res = rollout_model(family, code, code, MISSION[family], initial_state, schedule, timeout=timeout)
    if not res.get("ok"):
        return {"ok": False, "error": res.get("error"), "first_error": 1, "rows": []}
    rows = res["rows"]
    matched = []
    first_error = None
    reward_err_sum = 0.0
    state_div = 0
    incorrect_done = 0
    for i, tr in enumerate(truth):
        if i >= len(rows):
            first_error = first_error or (i + 1)
            matched.append(False)
            continue
        pr = rows[i]
        ok = bool(pr.get("ok"))
        if ok:
            good = (pr["state"] == tr["state"] and abs(pr["reward"] - tr["reward"]) <= 1e-6 and bool(pr["done"]) == tr["done"])
        else:
            good = False
        matched.append(good)
        if not good and first_error is None:
            first_error = i + 1
        if ok:
            if abs(pr["reward"] - tr["reward"]) > 1e-6:
                reward_err_sum += abs(pr["reward"] - tr["reward"])
            if pr["state"] != tr["state"]:
                state_div += 1
            if bool(pr["done"]) and not tr["done"]:
                incorrect_done += 1
        else:
            break
    complete = {}
    for H in HORIZONS:
        complete[str(H)] = bool(all(matched[:H])) and len(matched) >= H and len(rows) >= H
    prefix_acc = {}
    for H in HORIZONS:
        consider = matched[:H]
        prefix_acc[str(H)] = pct(sum(1 for x in consider if x), len(consider)) if consider else None
    return {"ok": True, "matched": matched, "first_error": first_error,
            "complete": complete, "prefix_acc_pct": prefix_acc,
            "state_divergence_steps": state_div, "reward_error_sum": reward_err_sum,
            "incorrect_goal_completions": incorrect_done,
            "emitted": len(rows), "requested": len(schedule),
            "timing": res.get("sandbox", {}).get("elapsed_sec")}


def eval_closed_loop(family, code, truth, initial_state, timeout=120):
    queries = []
    prev = initial_state
    for tr in truth:
        queries.append([prev, tr["action"]])
        prev = tr["state"]
    res = predict_queries(family, code, code, MISSION[family], queries, timeout=timeout)
    preds = res.get("predictions") or []
    if len(preds) != len(truth):
        preds = preds + [{"ok": False, "error": res.get("error", "missing")}] * (len(truth) - len(preds))
    matched = []
    errors = 0
    for tr, p in zip(truth, preds):
        if p.get("ok"):
            good = (p["state"] == tr["state"] and abs(p["reward"] - tr["reward"]) <= 1e-6 and bool(p["done"]) == tr["done"])
            matched.append(good)
            if not good:
                errors += 1
        else:
            matched.append(False)
            errors += 1
    complete = {}
    for H in HORIZONS:
        complete[str(H)] = bool(all(matched[:H])) and len(matched) >= H
    return {"matched": matched, "one_step_acc_pct": pct(len(matched) - errors, len(matched)),
            "complete": complete, "emitted": sum(1 for p in preds if p.get("ok")),
            "requested": len(truth), "errors": errors}


def main():
    t0 = time.time()
    records = []
    first_errors = []
    for family in FAMILIES:
        world = FROZEN_MODULE.WORLDS[FAMILIES.index(family)]
        for seed in LONG_SEEDS:
            for arm, code in (("exact", CORRECT[family]), ("partial", PARTIAL[family])):
                if arm == "exact":
                    schedule = FROZEN_MODULE.make_schedule(world, 10000, seed)
                else:
                    schedule = FROZEN_MODULE.partial_schedule(world, 10000, seed)
                truth = truth_rows(family, schedule)
                initial = truth[0]["state"] if truth else None
                # initial observation must be pre-step state; reconstruct from world.initial
                init_flat = {k: (bool(v) if isinstance(v, bool) else int(v)) for k, v in
                             zip(SCHEMA[family], world.initial())}
                t1 = time.time()
                ol = eval_open_loop(family, code, init_flat, schedule, truth)
                cl = eval_closed_loop(family, code, truth, init_flat)
                rec = {
                    "family": family, "seed": seed, "arm": arm,
                    "schedule_kind": "exact" if arm == "exact" else "partial_trigger",
                    "horizon": len(schedule),
                    "open_loop": {k: v for k, v in ol.items() if k not in ("matched",)},
                    "closed_loop": {k: v for k, v in cl.items() if k not in ("matched",)},
                    "elapsed_sec": time.time() - t1,
                }
                if ol.get("ok"):
                    rec["open_loop"]["first_error_example"] = None
                    fe = ol.get("first_error")
                    if fe and fe <= len(truth):
                        rec["open_loop"]["first_error_example"] = {
                            "step": fe, "action": truth[fe - 1]["action"],
                            "truth_state": truth[fe - 1]["state"],
                            "truth_reward": truth[fe - 1]["reward"],
                        }
                        first_errors.append({"family": family, "seed": seed, "arm": arm,
                                             "step": fe, "action": truth[fe - 1]["action"]})
                records.append(rec)
                print(f"[E] {family:22s} seed={seed} arm={arm:7s} first_err={ol.get('first_error')} "
                      f"OL_10k={ol['complete'].get('10000') if ol.get('ok') else 'ERR'} "
                      f"CL_acc={cl['one_step_acc_pct']:.2f}% t={time.time()-t1:.1f}s", flush=True)

    def agg(arm, kind):
        rs = [r for r in records if r["arm"] == arm]
        out = {"runs": len(rs)}
        for H in HORIZONS:
            key = str(H)
            if kind == "open_loop":
                comp = sum(1 for r in rs if r["open_loop"].get("complete", {}).get(key))
                acc = [r["open_loop"].get("prefix_acc_pct", {}).get(key) for r in rs]
                out[f"H{H}_complete"] = comp
                out[f"H{H}_complete_pct"] = pct(comp, len(rs))
                out[f"H{H}_mean_prefix_acc_pct"] = (sum(a for a in acc if a is not None) / len([a for a in acc if a is not None])) if any(a is not None for a in acc) else None
            else:
                comp = sum(1 for r in rs if r["closed_loop"].get("complete", {}).get(key))
                out[f"H{H}_complete"] = comp
                out[f"H{H}_complete_pct"] = pct(comp, len(rs))
        out["runs_with_any_error"] = sum(1 for r in rs if (r["open_loop"].get("first_error") or 0) > 0)
        fes = [r["open_loop"]["first_error"] for r in rs if r["open_loop"].get("first_error")]
        out["first_error_steps"] = sorted(fes)
        if fes:
            s = sorted(fes)
            out["first_error_median"] = s[len(s) // 2] if len(s) % 2 else (s[len(s)//2 - 1] + s[len(s)//2]) / 2
        out["state_divergence_steps"] = sum(r["open_loop"].get("state_divergence_steps", 0) for r in rs)
        out["reward_error_sum"] = sum(r["open_loop"].get("reward_error_sum", 0.0) for r in rs)
        out["incorrect_goal_completions"] = sum(r["open_loop"].get("incorrect_goal_completions", 0) for r in rs)
        return out

    summary = {"tests": {f"{arm}_{kind}": agg(arm, kind) for arm in ("exact", "partial") for kind in ("open_loop", "closed_loop")},
               "long_seeds": LONG_SEEDS, "horizons": HORIZONS,
               "wall_seconds": time.time() - t0,
               "notes": "Exact/partial models are planted executable programs evaluated without LLM. Partial models omit the same one mechanism as REALITY-QUAL partial IR."}
    save("test_e_long_horizon.json", {"summary": summary, "records": records})
    save_trace("counterexamples/long_horizon_first_errors.json", first_errors)
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk in ("runs", "runs_with_any_error", "first_error_median", "H100_complete_pct", "H1000_complete_pct", "H10000_complete_pct")} for k, v in summary["tests"].items()}, indent=1))


if __name__ == "__main__":
    main()
