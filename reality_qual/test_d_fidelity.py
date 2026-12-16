"""Test D: long-horizon open-loop fidelity against independent executable worlds.

Two arms are reported separately:
  exact    - manually supplied Graph IR represents the world's mechanisms.
  partial  - one real mechanism is omitted from the declared model (listed per
             world). SafeDecisions cannot discover the omitted mechanism.
"""
import json, random, statistics, sys, time
from common import Driver, save, pct, SEED
from worlds import WORLDS, make_schedule, partial_schedule, replay, check_world

HORIZONS = [1, 10, 100, 1000, 10000]


def run_world(drv, world, mode, horizon, seed):
    sched = partial_schedule(world, horizon, seed) if mode == "partial" else make_schedule(world, horizon, seed)
    rows = replay(world, sched)
    req = {"op": "run", "domain": world.spec(mode), "trajectory": sched, "engine": "incremental"}
    t0 = time.perf_counter()
    got = drv.request(req)
    wall = time.perf_counter() - t0
    matched = 0
    first_error = None
    emitted = len(got.get("steps", [])) if got.get("ok") else len(got.get("steps", []))
    error = None
    if not got.get("ok"):
        error = dict(stage=got.get("stage"), at=got.get("at"), message=got.get("error"))
    gsteps = got.get("steps", [])
    for i, (g, e) in enumerate(zip(gsteps, rows)):
        bad = check_world(world, e, g)
        if bad:
            if first_error is None:
                first_error = dict(step=i + 1, action=sched[i], tags=bad,
                                   predicted=g.get("state"), observed=e["state"],
                                   predicted_reward=g.get("reward"), observed_reward=e["reward"])
            break
        matched += 1
    if first_error is None and error is not None:
        at = error.get("at")
        step = (at + 1) if isinstance(at, int) else matched + 1
        exp = rows[min(step - 1, len(rows) - 1)] if rows else None
        first_error = dict(step=step, action=sched[min(step - 1, len(sched) - 1)] if sched else None,
                           tags=["action_rejected"], error=error,
                           predicted=None, observed=exp["state"] if exp else None,
                           causal_rule=world.partial_gap)
    if error is None and len(gsteps) < len(sched):
        # Should not happen for a valid schedule, but never treat a truncated
        # prediction as a completed trajectory.
        first_error = first_error or dict(step=len(gsteps) + 1, tags=["truncated"])
    return dict(
        world=world.family, mode=mode, seed=seed, requested=len(sched), emitted=emitted,
        matched=matched, first_error=first_error, error=error, wall_seconds=wall,
        complete=(error is None and first_error is None and matched == len(sched) == horizon),
    )


def main(quick=False):
    drv = Driver()
    maybe = [1, 100, 1000, 10000] if quick else HORIZONS
    seeds = [SEED + 11] if quick else [SEED + 11, SEED + 29, SEED + 47]
    max_horizon = 1000 if quick else 10000
    records = []
    t0 = time.perf_counter()
    try:
        for w in WORLDS:
            for seed in seeds:
                for mode in ("exact", "partial"):
                    r = run_world(drv, w, mode, max_horizon, seed)
                    r["horizons"] = {}
                    for h in maybe:
                        r["horizons"][str(h)] = dict(
                            requested=h,
                            partial_complete=h <= r["requested"] and r["complete"] and r["matched"] >= h if r["emitted"] >= h else False,
                            prefix_accuracy_pct=pct(min(r["matched"], h), h),
                            first_error_at_or_before_h=(r["first_error"] is not None and r["first_error"]["step"] <= h),
                        )
                    records.append(r)
    finally:
        drv.close()
    summary = {}
    for mode in ("exact", "partial"):
        ms = [r for r in records if r["mode"] == mode]
        summary[mode] = dict(
            runs=len(ms),
            complete_max_horizon=dict(k=sum(1 for r in ms if r["complete"]), n=len(ms)),
            emitted_total=sum(r["emitted"] for r in ms),
            matched_total=sum(r["matched"] for r in ms),
            requested_total=sum(r["requested"] for r in ms),
            first_error_steps=[r["first_error"]["step"] for r in ms if r["first_error"] is not None],
            by_horizon={},
        )
        for h in HORIZONS:
            summary[mode]["by_horizon"][str(h)] = dict(
                requested_runs=len(ms),
                complete=sum(1 for r in ms if r["complete"] and r["matched"] >= h) if h <= max_horizon else 0,
                prefix_accuracy_pct=pct(sum(min(r["matched"], h) for r in ms), h * len(ms)),
            )
        fe = summary[mode]["first_error_steps"]
        summary[mode]["first_error_median"] = statistics.median(fe) if fe else None
        summary[mode]["first_error_min"] = min(fe) if fe else None
        summary[mode]["first_error_max"] = max(fe) if fe else None
    summary["per_world_partial"] = []
    for w in WORLDS:
        rs = [r for r in records if r["world"] == w.family and r["mode"] == "partial"]
        fe = [r["first_error"]["step"] for r in rs if r["first_error"]]
        summary["per_world_partial"].append(dict(
            world=w.family, latent_gap=w.partial_gap, runs=len(rs),
            first_error_steps=fe, median_first_error=statistics.median(fe) if fe else None,
            complete=sum(1 for r in rs if r["complete"]),
            accepted_predictions=sum(r["emitted"] for r in rs),
            wrong_accepted_predictions=sum(max(0, r["emitted"] - r["matched"]) for r in rs),
        ))
    summary["wall_seconds"] = time.perf_counter() - t0
    summary["horizons"] = maybe
    summary["max_horizon"] = max_horizon
    summary["seeds"] = seeds
    save("test_d_long_horizon.json", dict(summary=summary, records=records))
    print(json.dumps(summary, indent=1))
    return summary


if __name__ == "__main__":
    main("--quick" in sys.argv)
