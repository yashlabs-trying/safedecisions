"""Independent long-horizon qualification on benchmark V2."""
from __future__ import annotations
import copy, json, math, random, statistics, sys, time, signal
from collections import Counter, defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qualification.bench_v2 import V2World, BenchAdapter
from qualification.evaluate_v2 import discover_one, truth_trajectory, random_schedule, evaluate_model, save, wilson, pct, _TimeLimit, _alarm
from phase17 import expr as E
from phase17.model import LearnedWorldModel, ActionRule, UnknownModel
from phase17.uncertainty import QualifiedSimulator
from phase17.drift import DriftMonitor
from phase17.evidence import EvidenceStore
from phase17.interaction import Outcome

RAW = ROOT / "reports" / "phase17-qualification" / "raw"
HORIZONS = [1, 10, 20, 40, 70, 80, 100, 250, 1000, 10000]

def exact_resource_gate_model(spec):
    p = spec["params"]; rn = p["rename"]
    names = ["v0","v1","v2","v3"]
    def e(op,a,b=None): return E.Op(op,a,b) if b is not None else E.Op(op,a)
    cap = p["cap"]
    actions = {}
    # state vars: v0 resource, v1 enabled, v2 spare; v3 derived ready
    init = tuple(p["initial_full"])
    # effects use pre-state; derived ready recomputed
    actions[rn["collect"]] = ActionRule(rn["collect"], E.const(True), {"v0": E.If(E.Op("ge", E.Var("v0"), E.const(cap)), E.const(cap), E.Op("add", E.Var("v0"), E.const(1)))})
    actions[rn["spend"]] = ActionRule(rn["spend"], E.Op("gt", E.Var("v0"), E.const(0)), {"v0": E.Op("sub", E.Var("v0"), E.const(1))})
    actions[rn["enable"]] = ActionRule(rn["enable"], E.Op("eq", E.Var("v1"), E.const(0)), {"v1": E.const(1)})
    actions[rn["disable"]] = ActionRule(rn["disable"], E.Op("eq", E.Var("v1"), E.const(1)), {"v1": E.const(0)})
    actions[rn["reserve"]] = ActionRule(rn["reserve"], E.Op("and", E.Op("gt", E.Var("v0"), E.const(0)), E.Op("lt", E.Var("v2"), E.const(p["spare_cap"]))), {"v0": E.Op("sub", E.Var("v0"), E.const(1)), "v2": E.Op("add", E.Var("v2"), E.const(1))})
    actions[rn["release"]] = ActionRule(rn["release"], E.Op("gt", E.Var("v2"), E.const(0)), {"v2": E.Op("sub", E.Var("v2"), E.const(1)), "v0": E.Op("add", E.Var("v0"), E.const(1))})
    m = LearnedWorldModel(
        name="exact_control_resource_gate", env_id=spec["id"], var_names=names,
        var_types={"v0":"int","v1":"int","v2":"int","v3":"int"}, initial=init,
        derived_rules={"v3": E.If(E.Op("and", E.Op("eq", E.Var("v1"), E.const(1)), E.Op("gt", E.Var("v0"), E.const(0))), E.const(1), E.const(0))},
        derived_order=["v3"], actions=actions,
        reward_expr=E.If(E.Var("v3"), E.const(1.0), E.const(0.0)),
        termination_expr=E.const(False), invariant_exprs=[E.Op("ge", E.Var("v0"), E.const(0))],
    )
    m.metadata["validated"] = True
    m.compile_python()
    return m

def eval_prefix(raw_rows, actions, horizons):
    # raw_rows already evaluated for full schedule; compute prefix stats
    out = {}
    first = raw_rows.get("first_error")
    matched = raw_rows.get("matched", 0)
    n = len(actions)
    for h in horizons:
        if h > n:
            continue
        complete = matched >= h and (first is None or first["step"] > h)
        out[str(h)] = {"requested": h, "complete": complete, "matched": min(matched, h), "accuracy_pct": pct(min(matched,h), h)}
    return out

def main():
    man = json.loads((ROOT/"qualification/benchmark_v2_manifest.json").read_text())
    full = json.loads((RAW/"v2_full_budget250.json").read_text())
    by_id = {r["id"]: r for r in full["records"]}
    specs = man["environments"]
    # All requested environments: 80-step open-loop from full raw test trajectories.
    all80 = []
    for r in full["records"]:
        t1 = r.get("test_raw_1") or {}; t2 = r.get("test_raw_2") or {}
        all80.append({"id": r["id"], "category": r["category"], "kind": r["kind"],
                      "success": r.get("construction_success"),
                      "complete_80_t1": bool(t1.get("complete")), "complete_80_t2": bool(t2.get("complete")),
                      "acc1": t1.get("matched",0)/max(1,t1.get("requested",1)), "acc2": t2.get("matched",0)/max(1,t2.get("requested",1)),
                      "first1": t1.get("first_error"), "first2": t2.get("first_error")})
    # Select success IDs for long horizons (all successes; skip >250 for real_software).
    success_ids = [r["id"] for r in full["records"] if r.get("construction_success")]
    records = []
    t0 = time.perf_counter()
    for idx, spec in enumerate(specs):
        if spec["id"] not in success_ids:
            continue
        if spec["kind"] in ("git_real",):
            continue
        maxh = 250 if spec["category"] == "real_software" else 10000
        res, adapter, wall, timed_out, err = discover_one(spec, 250, seed=7000 + idx, timeout=20.0)
        if res is None:
            continue
        actions = random_schedule(spec, maxh, spec["seed"] + 930001)
        # evaluate raw and qualified prefixes on the same long schedule
        raw = evaluate_model(res.model, res.store, spec, actions, use_qualified=False)
        # compute horizon prefixes from raw
        first = raw.get("first_error"); matched = raw.get("matched",0)
        hstats = {}
        for h in HORIZONS:
            if h > maxh: continue
            hstats[str(h)] = {"complete": bool(matched >= h and (first is None or first["step"] > h)),
                              "accuracy_pct": pct(min(matched,h), h), "matched": min(matched,h)}
        # adaptive qualified simulation over first 100 steps (state from truth trajectory input sequence)
        sample = actions[:min(100,maxh)]
        qual = evaluate_model(res.model, res.store, spec, sample, use_qualified=True)
        # closed-loop prediction (feed true state each step, model predicts one step)
        closed = evaluate_model(res.model, res.store, spec, sample, use_qualified=False) if False else None
        # closed-loop = truth-state-conditioned one-step predictions; evaluate_model already feeds truth state
        # so raw on a schedule is open-loop? No: evaluate_model feeds truth state each step. Need open-loop separately below.
        records.append({"id": spec["id"], "category": spec["category"], "kind": spec["kind"], "max_horizon": maxh,
                        "open_loop_raw": raw, "horizons": hstats,
                        "qualified_100": qual})
        if idx % 10 == 0:
            print("long", idx, spec["id"], spec["kind"], "complete80", hstats.get("80",{}).get("complete"), flush=True)
    # Recompute true open-loop simulation for successful models (no state resync) up to 1000/10000.
    # (evaluate_model feeds observed truth state each step; this is closed-loop/reality-conditioned prediction.
    #  For open-loop we must advance the model's own state.)
    from qualification.evaluate_v2 import compare_prediction
    open_records = []
    for idx, spec in enumerate(specs):
        if spec["id"] not in success_ids: continue
        if spec["kind"] in ("git_real",): continue
        maxh = 250 if spec["category"] == "real_software" else 10000
        res, adapter, wall, timed_out, err = discover_one(spec, 250, seed=7000 + idx, timeout=20.0)
        if res is None: continue
        model = res.model; model.compile_python()
        actions = random_schedule(spec, maxh, spec["seed"] + 940001)
        rows = truth_trajectory(spec, actions)
        w = V2World(copy.deepcopy(spec)); w.params.pop("_draws", None); w.params["_step_n"] = 0
        state = tuple(w.observe(w.initial_full()))
        matched=0; first=None; emitted=0
        for i,row in enumerate(rows):
            out = model.step(state, row["action"]); emitted += 1
            bad = compare_prediction(out.state,out.accepted,out.reward,out.terminated,out.invariants,row)
            if bad:
                if first is None: first={"step":i+1,"action":row["action"],"tags":bad}
                # advance using model state (open-loop) not reality
                state = tuple(out.state) if out.state is not None else state
            else:
                matched += 1; state = tuple(row["state"])  # same as model if correct; prevents drift on mismatch? we should use model own state strictly
        # redo strict open-loop state = model output always
        state = tuple(w.observe(w.initial_full())); matched2=0; first2=None
        for i,row in enumerate(rows):
            out = model.step(state, row["action"])
            bad = compare_prediction(out.state,out.accepted,out.reward,out.terminated,out.invariants,row)
            if bad and first2 is None: first2={"step":i+1,"action":row["action"],"tags":bad}
            if not bad: matched2 += 1
            state = tuple(out.state) if out.state is not None else state
        hstats={}
        for h in HORIZONS:
            if h>maxh: continue
            hstats[str(h)]={"complete": bool(matched2>=h and (first2 is None or first2["step"]>h)), "accuracy_pct": pct(min(matched2,h),h)}
        open_records.append({"id":spec["id"],"category":spec["category"],"kind":spec["kind"],
                             "closed_loop":raw if False else None,
                             "open_loop": {"matched":matched2,"requested":len(rows),"complete":matched2==len(rows),"first_error":first2,"horizons":hstats}})
    # exact control model test
    exact_spec = next(s for s in specs if s["kind"]=="resource_gate")
    exact_m = exact_resource_gate_model(exact_spec)
    exact_actions = random_schedule(exact_spec, 10000, exact_spec["seed"]+950001)
    exact_eval = evaluate_model(exact_m, None, exact_spec, exact_actions, use_qualified=False)
    # dynamic change / drift subset: use records from full for dynamic_change, attempt detection/correction for 5 cases
    dynamic = []
    for spec in [s for s in specs if s["category"]=="dynamic_change"][:5]:
        res, adapter, wall, timed_out, err = discover_one(spec, 250, seed=7000 + specs.index(spec), timeout=20.0)
        if res is None: continue
        model=res.model
        sched=random_schedule(spec,80,spec["seed"]+960001)
        rows=truth_trajectory(spec,sched)
        store=copy.deepcopy(res.store)
        mon=DriftMonitor(model,store)
        ia=BenchAdapter(V2World(copy.deepcopy(spec)))
        st=ia.reset(); event=None; first_err=None
        pred_model=copy.deepcopy(model); pred_model.compile_python()
        for i,row in enumerate(rows):
            pred=pred_model.step(st,row["action"])
            bad = any(compare_prediction(pred.state,pred.accepted,pred.reward,pred.terminated,pred.invariants,row))
            if bad and first_err is None: first_err={"step":i+1,"action":row["action"],"tags":compare_prediction(pred.state,pred.accepted,pred.reward,pred.terminated,pred.invariants,row)}
            out=ia.execute(row["action"])
            ev=mon.observe(st,row["action"],out,step=i)
            if ev and event is None: event={"step":i+1,"kind":ev.kind,"action":row["action"],"reason":ev.reason}
            st=out.state
        dynamic.append({"id":spec["id"],"kind":spec["kind"],"success_initial":by_id[spec["id"]].get("construction_success"),
                        "first_error_open":first_err,"drift_event":event})
    summary = {
        "provider_note": "All requested 80-step results are from full V2 run; >80-step results rerun discovery for successful IDs.",
        "all_80_requested": {"n":len(all80), "success":sum(1 for x in all80 if x["success"]),
                             "complete_80_t1":sum(1 for x in all80 if x["complete_80_t1"]),
                             "complete_80_t2":sum(1 for x in all80 if x["complete_80_t2"]),
                             "complete_both":sum(1 for x in all80 if x["complete_80_t1"] and x["complete_80_t2"]),
                             "by_category": {c:{ "n":sum(1 for x in all80 if x["category"]==c),
                                                  "complete_t1":sum(1 for x in all80 if x["category"]==c and x["complete_80_t1"]),
                                                  "complete_t2":sum(1 for x in all80 if x["category"]==c and x["complete_80_t2"])} for c in sorted({x["category"] for x in all80})}},
        "closed_loop_conditioned": {"note":"evaluate_model feeds observed truth state each step; these are 80-step conditioned predictions, not open-loop.",
                                     "successful_count": len(records)},
        "open_loop_successful": open_records,
        "exact_control_model": {"id": exact_spec["id"], "kind": exact_spec["kind"], "requested":10000, "matched":exact_eval.get("matched"),
                                "complete":exact_eval.get("complete"), "first_error":exact_eval.get("first_error")},
        "dynamic_change_cases": dynamic,
        "wall_seconds": time.perf_counter()-t0,
    }
    save("v2_long_horizon.json", summary)
    print(json.dumps({k:v for k,v in summary.items() if k not in ("open_loop_successful",) },indent=1,default=str)[:4000])
    print("long script done")

if __name__=="__main__":
    main()
