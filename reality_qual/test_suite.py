"""Frozen 120-instance environment manifest and suite-level fidelity run."""
import json, random, sys, time
from common import Driver, save, load, SEED, pct
from worlds import WORLDS, make_schedule, partial_schedule, replay, check_world

FAMILY_BY_WORLD = {w.family: w for w in WORLDS}
DEV_SEALED = ["filesystem", "git_repository", "sqlite_database", "software_python"]
HELD_OUT = ["infrastructure", "distributed_workflow"]


def build_manifest():
    rng = random.Random(SEED)
    cases = []
    idx = 0
    for split, families, per_cell in (("development", DEV_SEALED, 10), ("sealed", DEV_SEALED, 10), ("held_out", HELD_OUT, 20)):
        for fam in families:
            for j in range(per_cell):
                cases.append(dict(
                    id=f"rq-{idx:03d}", split=split, family=fam, seed=rng.randrange(1, 2**31 - 1),
                    instance=j, horizon=200, generation_seed=SEED,
                    implementation="synthetic_executable",
                    provenance="REALITY-QUAL frozen generator; independent Python transition authority",
                ))
                idx += 1
    assert len(cases) == 120
    return cases


def main():
    cases = load("environment_suite.json")
    if not cases:
        cases = build_manifest()
        save("environment_suite.json", dict(seed=SEED, frozen=True, cases=cases))
    else:
        cases = cases["cases"]
    drv = Driver(); t0 = time.perf_counter(); recs = []
    try:
        for c in cases:
            w = FAMILY_BY_WORLD[c["family"]]
            h = 100  # suite smoke horizon; long-horizon arms use 10,000 separately
            for mode in ("exact", "partial"):
                sched = partial_schedule(w, h, c["seed"]) if mode == "partial" else make_schedule(w, h, c["seed"])
                rows = replay(w, sched)
                got = drv.request({"op": "run", "domain": w.spec(mode), "trajectory": sched, "engine": "incremental"})
                matched = 0; first = None; emitted = len(got.get("steps", []))
                if not got.get("ok"):
                    first = dict(stage=got.get("stage"), at=got.get("at"), error=got.get("error"))
                for i, (g, e) in enumerate(zip(got.get("steps", []), rows)):
                    bad = check_world(w, e, g)
                    if bad:
                        first = first or dict(step=i + 1, action=sched[i], tags=bad)
                        break
                    matched += 1
                recs.append(dict(id=c["id"], split=c["split"], family=c["family"], mode=mode,
                                 seed=c["seed"], requested=len(sched), emitted=emitted,
                                 matched=matched, first_error=first,
                                 complete=(first is None and matched == len(sched))))
    finally:
        drv.close()
    summary = dict(instances=len(cases), transitions_requested=sum(r["requested"] for r in recs),
                   exact=dict(runs=sum(1 for r in recs if r["mode"] == "exact"),
                              complete=sum(1 for r in recs if r["mode"] == "exact" and r["complete"])),
                   partial=dict(runs=sum(1 for r in recs if r["mode"] == "partial"),
                                complete=sum(1 for r in recs if r["mode"] == "partial" and r["complete"]),
                                first_error_steps=[r["first_error"]["step"] for r in recs
                                                   if r["mode"] == "partial" and r["first_error"] and "step" in r["first_error"]]),
                   by_split={}, wall_seconds=time.perf_counter() - t0)
    for split in ("development", "sealed", "held_out"):
        rs = [r for r in recs if r["split"] == split]
        summary["by_split"][split] = dict(
            instances=len({r["id"] for r in rs}),
            exact_complete=sum(1 for r in rs if r["mode"] == "exact" and r["complete"]),
            partial_complete=sum(1 for r in rs if r["mode"] == "partial" and r["complete"]),
            exact_accuracy_pct=pct(sum(r["matched"] for r in rs if r["mode"] == "exact"), sum(r["requested"] for r in rs if r["mode"] == "exact")),
        )
    save("test_suite.json", dict(summary=summary, records=recs))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
