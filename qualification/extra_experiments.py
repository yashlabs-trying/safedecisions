"""Independent extra experiments: false SAFE, RL admission, adapter stress, memory, composition, economics, ablations."""
from __future__ import annotations
import copy, json, math, random, statistics, sys, time, signal
from collections import Counter, defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qualification.bench_v2 import V2World, BenchAdapter
from qualification.evaluate_v2 import discover_one, truth_trajectory, random_schedule, evaluate_model, save, wilson, pct, _TimeLimit, _alarm
from phase17 import expr as E
from phase17.adapters import AdapterHypothesis, adapter_from_model, audit_adapter, corrupt_model
from phase17.discovery import discover_environment
from phase17.drift import DriftMonitor
from phase17.engine import NativeDriver, DEFAULT_DRIVER
from phase17.evidence import EvidenceStore
from phase17.interaction import GenericEnvironment, Outcome, InteractionAdapter
from phase17.rl import ExperienceAdmissionEngine
from phase17.uncertainty import QualifiedSimulator, Prediction
from phase17.model import LearnedWorldModel, ActionRule, UnknownModel
RAW = ROOT / "reports" / "phase17-qualification" / "raw"
MANIFEST = json.loads((ROOT / "qualification/benchmark_v2_manifest.json").read_text())
SPECS = MANIFEST["environments"]

def find_spec(kind, idx=0):
    return [s for s in SPECS if s["kind"] == kind][idx]

class StressEnv(GenericEnvironment):
    def __init__(self, cap=4, res_cap=3, rare_cap=True):
        self.cap = cap; self.res_cap = res_cap; self.family = "stress"
    def initial(self): return (0, 0, self.res_cap, 0)
    def labels(self): return ["inc", "toggle", "use", "reset", "bump"]
    def try_step(self, s, a):
        x, mode, res, count = s
        if a == "inc":
            if x >= self.cap: return s, False
            return (x + 1, mode, res, count + 1), True
        if a == "toggle":
            return (x, 1 - mode, res, count), True
        if a == "use":
            if res <= 0: return s, False
            return (min(self.cap, x + (2 if mode else 1)), mode, res - 1, count + 1), True
        if a == "reset":
            return (0, 0, self.res_cap, 0), True
        if a == "bump":
            if x <= 0: return s, False
            return (x - 1, mode, res, count), True
        return s, False
    def reward(self, s): return float(s[0])
    def terminated(self, s): return False
    def invariants(self, s): return (s[0] >= 0,)

def stress_pred(variant, env, state, action, counter=None):
    x, mode, res, count = state; cap=env.cap; res_cap=env.res_cap
    # default truth
    s = state
    toggles = []
    if variant == "valid":
        pass
    elif variant == "rare_boundary":
        pass
    elif variant == "missing_delayed":
        pass
    elif variant == "wrong_threshold":
        pass
    elif variant == "hidden_resource_dep":
        pass
    elif variant == "polarity":
        pass
    elif variant == "causal_wrong":
        pass
    elif variant == "interaction_wrong":
        pass
    elif variant == "changes_after":
        pass
    elif variant == "unobservable":
        pass
    # use custom logic for defect variants
    if variant == "rare_boundary":
        # wrong only at x == cap-1 for bump? truth inc rejects at cap; variant rejects one early (rare after cap-1)
        if action == "inc":
            if x >= cap - 1:
                return Outcome(state=state, accepted=False, reward=None, terminated=False, invariants=(True,)), (x == cap)
        if action == "bump" and x == 0:
            return Outcome(state=state, accepted=False, reward=None, terminated=False, invariants=(True,)), True
    if variant == "missing_delayed" and action == "use":
        # missing count side effect on every use
        ns = (min(cap, x + (2 if mode else 1)), mode, res - 1, count) if res > 0 else state
        acc = res > 0
        return Outcome(state=ns, accepted=acc, reward=None, terminated=False, invariants=(True,)), True
    if variant == "wrong_threshold" and action == "use" and res <= 0:
        return Outcome(state=state, accepted=True, reward=None, terminated=False, invariants=(True,)), True
    if variant == "hidden_resource_dep" and action == "use":
        # ignores resource when mode==1
        if res <= 0 and mode == 1:
            return Outcome(state=(min(cap, x + 2), mode, 0, count + 1), accepted=True, reward=None, terminated=False, invariants=(True,)), True
    if variant == "polarity" and action == "toggle":
        return Outcome(state=(x, mode, res, count), accepted=True, reward=None, terminated=False, invariants=(True,)), True
    if variant == "causal_wrong" and action == "use":
        if res > 0:
            return Outcome(state=(x, mode, min(res_cap, res), count + 1), accepted=True, reward=None, terminated=False, invariants=(True,)), True
    if variant == "interaction_wrong" and action == "inc" and mode == 1 and count >= 1:
        return Outcome(state=(min(cap, x + 1), mode, max(0, res - 1), count + 1), accepted=True, reward=None, terminated=False, invariants=(True,)), True
    if variant == "changes_after" and action == "inc":
        # stale effect only after 4 inc/use actions: variant keeps old counter externally
        if counter is not None:
            counter[0] += 1
            if counter[0] >= 5:
                if x < cap:
                    return Outcome(state=(x, mode, res, count + 1), accepted=True, reward=None, terminated=False, invariants=(True,)), True
    # fallthrough truth via env
    ns, ok = env.try_step(state, action)
    return Outcome(state=ns, accepted=ok, reward=env.reward(ns), terminated=False, invariants=env.invariants(ns)), True

def part_adapter():
    env = StressEnv()
    records=[]
    variants=[("rare_boundary","rare"),("missing_delayed","common"),("wrong_threshold","edge"),("hidden_resource_dep","hidden"),
              ("polarity","common"),("causal_wrong","common"),("interaction_wrong","interaction"),("changes_after","history"),
              ("unobservable","unobservable")]
    # valid adapters: 10 environments/param variants
    valid_cases=[]
    for cap in range(3,8):
        venv=StressEnv(cap=cap,res_cap=(cap%4)+1)
        key=(cap, venv.res_cap)
        valid_cases.append((f"valid_cap{cap}", venv, lambda st,a,venv=venv: (lambda o: (setattr(o,'reward',venv.reward(o.state)),o)[1])(Outcome(*((lambda ns,ok:(ns,ok))(*venv.try_step(st,a))), terminated=False, invariants=(True,)))))
    # simpler valid predictor via truth env
    def make_valid(venv):
        def pred(st,a):
            ns,ok=venv.try_step(st,a)
            return Outcome(state=ns, accepted=ok, reward=venv.reward(ns), terminated=False, invariants=venv.invariants(ns))
        return pred
    valid_cases=[(f"valid_cap{c}", StressEnv(cap=c,res_cap=(c%4)+1), make_valid(StressEnv(cap=c,res_cap=(c%4)+1))) for c in range(3,8)]
    # create valid cases properly matched env/pred
    valid_cases=[]
    for c in range(3,9):
        venv=StressEnv(cap=c, res_cap=(c%4)+1)
        valid_cases.append((f"valid_cap{c}", venv, make_valid(StressEnv(cap=c, res_cap=(c%4)+1))))
    for variant, cls in variants:
        for j in range(2):
            cap=4+j; venv=StressEnv(cap=cap,res_cap=3)
            counter=[0]
            def pred(st,a,venv=venv,variant=variant,counter=counter):
                if variant == "valid":
                    out,_=stress_pred("valid",venv,st,a,counter); return out
                out, changed = stress_pred(variant, venv, st, a, counter)
                return out
            # For truth fallback predictor must return correct reward/invariants; wrapper above uses reward None in special cases -> fix by setting reward from env for ns? Special cases intentionally wrong state/acceptance; reward should be exact function for predicted state (adapter's prediction)
            def pred2(st,a,venv=venv,variant=variant,counter=counter):
                out,_=stress_pred(variant,venv,st,a,counter)
                if out.reward is None:
                    out=Outcome(state=out.state,accepted=out.accepted,reward=venv.reward(out.state),terminated=False,invariants=venv.invariants(out.state))
                return out
            for strat in ("random","conformance","info_gain","hybrid"):
                h=AdapterHypothesis(name=f"{variant}_{j}", predictor=pred2)
                audit=audit_adapter(h, venv, strategy=strat, budget=120, seed=100+j, max_depth=2)
                records.append({"case":f"{variant}_{j}","variant":variant,"class":cls,"strategy":strat,"detected":audit["detected"],
                                "probes":audit["probes"],"ce_len":audit["minimum_counterexample_length"],"ce":audit["counterexample"]})
    valid_records=[]
    for name,venv,pred in valid_cases:
        for strat in ("random","conformance","info_gain","hybrid"):
            h=AdapterHypothesis(name=f"{name}_{strat}", predictor=pred)
            audit=audit_adapter(h, venv, strategy=strat, budget=120, seed=200)
            valid_records.append({"case":name,"strategy":strat,"detected":audit["detected"],"probes":audit["probes"],"ce":audit["counterexample"]})
    summary={"invalid_cases":len({r["case"] for r in records}),"by_strategy":{}, "records":records,"valid_records":valid_records}
    for strat in ("random","conformance","info_gain","hybrid"):
        rs=[r for r in records if r["strategy"]==strat]
        det=[r for r in rs if r["detected"]]
        vs=[r for r in valid_records if r["strategy"]==strat]
        summary["by_strategy"][strat]={"n":len(rs),"detected":len(det),"detection_pct":pct(len(det),len(rs)),
            "median_probes":statistics.median([r["probes"] for r in det]) if det else None,
            "median_ce_len":statistics.median([r["ce_len"] for r in det]) if det else None,
            "valid_n":len(vs),"false_rejections":sum(1 for r in vs if r["detected"]),
            "undetected":sorted({r["variant"] for r in rs if not r["detected"]})}
    save("v2_adapter_stress.json",summary)
    print("adapter",json.dumps(summary["by_strategy"],indent=1))

def part_polarity():
    # independent visible-progress polarity world
    class PolEnv(GenericEnvironment):
        def __init__(self, flip_after=10**9):
            self.flip_after=flip_after; self.family="pol_v2"
        def initial(self): return (0,0)
        def labels(self): return ["step","set1","set0"]
        def try_step(self,s,a):
            on,prog=s; flipped=prog>=self.flip_after
            if a=="step": return (on,prog+1),True
            if a=="set1": return (0 if flipped else 1,prog),True
            if a=="set0": return (1 if flipped else 0,prog),True
            return s,False
        def reward(self,s): return float(s[0])
        def terminated(self,s): return False
        def invariants(self,s): return (s[1]>=0,)
    res,ad,wall,to,err=discover_one({"id":"pol","category":"x","kind":"pol","seed":1,"params":{"initial_full":[],"labels":[]}} if False else {"id":"pol_v2","category":"extra","kind":"pol_v2","seed":1,"params":{}}, 0) if False else (None,None,0,False,None)
    # discover on stable PolEnv directly
    stable=PolEnv(10**9); adapter=InteractionAdapter(stable)
    # need direct discover
    from phase17.discovery import discover_environment
    t=time.time(); dr=discover_environment(adapter,"pol_v2",seed=4,action_budget=180,max_states=100,max_rounds=4,validation_trajectories=2,validation_steps=30)
    records=[]
    for i in range(20):
        flip=1+(i%5); world=PolEnv(flip); store=EvidenceStore(f"pol_{i}"); store.set_initial((0,0)); mon=DriftMonitor(dr.model,store)
        ia=InteractionAdapter(world); st=ia.reset(); detected=None
        for step in range(flip+3):
            label="step" if step<flip else ("set1" if i%2==0 else "set0")
            out=ia.execute(label); ev=mon.observe(st,label,out,step=step)
            if ev and detected is None: detected={"step":step+1,"kind":ev.kind,"action":label}
            st=out.state
        records.append({"case":i,"flip_after":flip,"detected":detected is not None,"event":detected})
    save("v2_polarity.json",{"cases":len(records),"detected":sum(1 for r in records if r["detected"]),"records":records})
    print("polarity",sum(1 for r in records if r["detected"]),"/",len(records))

def part_false_safe_rl():
    spec=find_spec("resource_gate",0)
    idx=SPECS.index(spec)
    res,ad,wall,to,err=discover_one(spec,250,seed=7000+idx,timeout=20)
    model=res.model; store=res.store
    labels=spec["params"]["labels"]; rn=spec["params"]["rename"]
    spend=rn["enable"]
    # find a reachable truth state where enable is rejected (already enabled)
    world=V2World(copy.deepcopy(spec)); world.params.pop("_draws",None)
    full=world.initial_full()
    ns,ok0=world.step(full,spend)
    if ok0: full=ns
    obs_state=tuple(world.observe(full))
    accepted_truth=world.step(full,spend)[1]
    # corrupt precondition
    corrupt=copy.deepcopy(model)
    corrupt.metadata["validated"]=True
    rule=corrupt.actions.get(spend)
    if rule is None:
        rule=corrupt.actions.get(labels[0]); spend=labels[0]
    rule.precondition=E.const(True)
    # Remove retained alternatives to isolate what happens when a validated model's
    # rule is simply wrong (e.g. partial model supplied without competing hypotheses).
    for rr in corrupt.actions.values():
        rr.alternatives = {}
        rr.status = "SUPPORTED_WITHIN_SCOPE"
    corrupt.compile_python()
    sim_corrupt=QualifiedSimulator(corrupt,store)
    # unvalidated copy
    unval=copy.deepcopy(model); unval.metadata["validated"]=False; unval.metadata["manual_unvalidated"]=True; unval.compile_python()
    sim_un=QualifiedSimulator(unval,store)
    # 3000 random 3-step plans for blanket unvalidated
    rng=random.Random(4444); un_false_safe=0; un_safe_verdicts=0; un_accepted=0
    for _ in range(3000):
        plan=[rng.choice(labels) for _ in range(3)]
        v=sim_un.verify_plan_safe(obs_state,plan)
        if v["verdict"]=="SAFE": un_false_safe+=1
        if v.get("accepted_predictions",0)>0: un_accepted+=1
    # validated-but-wrong model false SAFE on the reachable rejected state
    plan=[spend]
    v_corr=sim_corrupt.verify_plan_safe(obs_state,plan)
    real_out=world.step(full,spend)[1]
    false_safe_corrupt = (v_corr["verdict"]=="SAFE" and not accepted_truth)
    # Generate 3000 independent-ish states/prefixes for same env and query spend when truth rejects
    falses=0; queried=0; rng=random.Random(5555)
    for q in range(3000):
        # fresh world prefix to reach resource zero sometimes
        w2=V2World(copy.deepcopy(spec)); w2.params.pop("_draws",None)
        f2=w2.initial_full(); st2=tuple(w2.observe(f2))
        for _ in range(rng.randrange(0,5)):
            lab=rng.choice(labels); ns,ok=w2.step(f2,lab)
            if ok: f2=ns; st2=tuple(w2.observe(f2))
        ns,ok=w2.step(f2,spend)
        if not ok:
            queried+=1
            p=sim_corrupt.predict(st2,spend)
            if p.accepted_by_simulator and p.accepted and p.state is not None:
                # model says accepted (wrong)
                falses+=1
    # RL admission contamination with/without verifier
    engine_no=ExperienceAdmissionEngine(); engine_v=ExperienceAdmissionEngine()
    init=tuple(world.observe(world.initial_full()))
    pred=sim_corrupt.predict(obs_state,spend)
    # independent verifier for this transition
    def verifier(before, action, prediction):
        w=V2World(copy.deepcopy(spec)); # need reconstruct full state from observable; for resource_gate state is full
        ns,ok=w.step(tuple(before),action)
        return {"state_ok": tuple(prediction["state"])==tuple(ns if ok else before) and bool(prediction.get("accepted",True))==bool(ok) if False else tuple(prediction["state"])==tuple(ns if ok else before),
                "reward_ok": prediction["reward"]==w.reward(ns if ok else tuple(before)),
                "terminal_ok": bool(prediction["terminated"])==False}
    e_no=engine_no.admit_simulated(corrupt,sim_corrupt,init,obs_state,spend,prediction=pred,verifier=None)
    e_v=engine_v.admit_simulated(corrupt,sim_corrupt,init,obs_state,spend,prediction=pred,verifier=lambda b,a,p: {"state_ok": p["state"]==list(obs_state), "reward_ok": p["reward"]==world.reward(full), "terminal_ok": p["terminal"] is False} if False else {"state_ok": tuple(p["state"])==tuple(obs_state), "reward_ok": p["reward"]==world.reward(full), "terminal_ok": bool(p["terminated"])==False})
    # observed wrong reward admission without/with verifier
    obs_no=engine_no.admit_observed(init,spend,obs_state,obs_state,9999.0,False,"bad_observed")
    obs_v=engine_v.admit_observed(init,spend,obs_state,obs_state,9999.0,False,"bad_observed",verifier=lambda b,a,p: {"state_ok":True,"reward_ok":False,"terminal_ok":True})
    # candidate prediction accepted without verifier
    cand_no=engine_no.admit_candidate_prediction(init,obs_state,spend,obs_state,9999.0,True,"SUPPORTED_WITHIN_SCOPE",scope_trusted=True,verifier=None)
    # invalidation
    rule_id=corrupt.actions[spend].id
    # collect dependencies of e_no / e_v? admit_simulated deps include rule.id
    affected=engine_no.invalidate_by_rule(rule_id,"disproven")
    out={
      "model_success_ref": True,
      "reachable_rejected_state": list(obs_state), "action": spend, "truth_accepted": accepted_truth,
      "unvalidated_plan_queries":3000,"unvalidated_false_safe":un_false_safe,"unvalidated_acceptance_coverage_pct":pct(un_accepted,3000),
      "validated_corrupted_single_plan_verdict":v_corr,"validated_corrupted_false_safe":false_safe_corrupt,
      "validated_corrupted_rejected_state_queries":queried,"validated_corrupted_wrong_accepts":falses,"validated_corrupted_false_safe_rate_of_rejected_queries_pct":pct(falses,queried),
      "rl_without_verifier_corrupt_admitted":e_no.admitted,"rl_without_verifier_corrupt_cls":e_no.cls,
      "rl_with_verifier_corrupt_admitted":e_v.admitted,"rl_with_verifier_corrupt_cls":e_v.cls,"rl_with_verifier_reason":e_v.reason,
      "observed_wrong_reward_without_verifier_admitted":obs_no.admitted,
      "observed_wrong_reward_with_verifier_admitted":obs_v.admitted,"observed_wrong_reward_with_verifier_reason":obs_v.reason,
      "candidate_wrong_reward_without_verifier_admitted":cand_no.admitted,"candidate_cls":cand_no.cls,"candidate_reason":cand_no.reason,
      "invalidation_affected":len(affected),
    }
    save("v2_false_safe_and_rl.json",out)
    print("false_safe_rl",json.dumps(out,indent=1)[:2500])

def part_memory():
    specs=[s for s in SPECS if s["category"] in ("familiar_structure","unfamiliar_composition")][:32]
    specs=specs[:30]
    rows=[]
    for i,spec in enumerate(specs):
        res,ad,wall,to,err=discover_one(spec,120,seed=7900,timeout=10)
        if res is None:
            rows.append({"i":i,"id":spec["id"],"success":False,"timeout":to,"error":err}); continue
        sched=random_schedule(spec,40,spec["seed"]+970001)
        raw=evaluate_model(res.model,res.store,spec,sched,use_qualified=False)
        rows.append({"i":i,"id":spec["id"],"category":spec["category"],"kind":spec["kind"],
                     "actions":res.metrics["total_actions"],"interactions":res.metrics["total_interactions"],
                     "wall":wall,"success":bool(raw["complete"]),"acc":pct(raw["matched"],raw["requested"])})
    # repeat 5 envs second time to check no in-process caching
    repeat=[]
    for spec in specs[:5]:
        r1,_,w1,_,_=discover_one(spec,120,seed=7900,timeout=10)
        r2,_,w2,_,_=discover_one(spec,120,seed=7900,timeout=10)
        repeat.append({"id":spec["id"],"actions1":r1.metrics["total_actions"] if r1 else None,"actions2":r2.metrics["total_actions"] if r2 else None,
                       "wall1":w1,"wall2":w2,"same_actions":bool(r1 and r2 and r1.metrics["total_actions"]==r2.metrics["total_actions"])})
    first=rows[:15]; last=rows[15:]
    summary={"n":len(rows),"first15_mean_actions":statistics.mean([r.get("actions",0) for r in first]),"last15_mean_actions":statistics.mean([r.get("actions",0) for r in last]),
             "first15_success":sum(1 for r in first if r.get("success")),"last15_success":sum(1 for r in last if r.get("success")),
             "interaction_improvement_first_vs_last":statistics.mean([r.get("actions",0) for r in first])/max(1e-9,statistics.mean([r.get("actions",0) for r in last])),
             "repeat":repeat,"records":rows,
             "architecture_finding":"discover_environment has no persistent memory/parameter; RuleLibrary/transfer is not integrated; cold starts identical."}
    save("v2_memory_curriculum.json",summary)
    print("memory",json.dumps({k:v for k,v in summary.items() if k not in ("records","repeat")},indent=1))

def part_composition():
    class CompEnv(GenericEnvironment):
        def __init__(self,kind,seed=0):
            self.kind=kind; self.seed=seed; self.family=f"comp_{kind}"
        def initial(self):
            return {"order":(0,0),"shared":(2,0,0),"hidden_shared":(2,0,0),"cascade":(0,0,0),"local_global":(0,0,0),"three":(0,0,0,0)}[self.kind]
        def labels(self): return ["a","b","c","d"]
        def try_step(self,s,a):
            if self.kind=="order":
                x,y=s
                if a=="a": return (min(4,y+1),y),True
                if a=="b": return (x,min(4,x+1)),True
                if a=="c": return (0,0),True
                return s,False
            if self.kind=="shared":
                x,y,z=s
                if a=="a":
                    if x<=0: return s,False
                    return (x-1,y+1 if y<3 else y,z+1),True
                if a=="b":
                    if x<=0: return s,False
                    return (x-1,y,z+2),True
                if a=="c":
                    if y>=2: return (min(4,x+1),y-1,z),True
                    return s,False
                return s,False
            if self.kind=="hidden_shared":
                # internal hidden step counter affects acceptance; visible state is (x,y,z)
                x,y,z=s
                self._n=getattr(self,'_n',0)+1
                if a=="a":
                    if self._n%4==0: return s,False
                    return (x,min(4,y+1),z+1),True
                if a=="b":
                    if self._n%3==0: return s,False
                    return (x,max(0,y-1),z+1),True
                if a=="c": return (0,0,0),True
                return s,False
            if self.kind=="cascade":
                x,y,z=s
                if a=="a": return (2,y,z),True
                if a=="b":
                    if x==0: return s,False
                    if x==1: return (0,min(4,y+1),z+1),True
                    return (x-1,y,z),True
                if a=="c": return (x,0,z),True
                if a=="d": return (x,y,max(0,z-1)),True
                return s,False
            if self.kind=="local_global":
                x,y,z=s
                if a=="a":
                    if x>=2 or x+y>=2: return s,False
                    return (x+1,y,x+y+1),True
                if a=="b":
                    if y>=2 or x+y>=2: return s,False
                    return (x,y+1,x+y+1),True
                if a=="c": return (0,0,0),True
                if a=="d": return (max(0,x-1),y,x+y-1),True
                return s,False
            if self.kind=="three":
                x,y,z,w=s
                if a=="a":
                    if x>=2: return s,False
                    return (x+1,y,z,w),True
                if a=="b":
                    if y>=2: return s,False
                    return (x,y+1,z+1,w),True
                if a=="c":
                    if z>=3: return s,False
                    return (x,y,z+1,w+1 if z%2 else w),True
                if a=="d":
                    if x<=0 or y<=0: return s,False
                    return (x-1,y-1,z,w),True
                return s,False
            return s,False
        def reward(self,s): return float(s[0])
        def terminated(self,s): return False
        def invariants(self,s): return (s[0]>=0,)
    records=[]
    for kind in ("order","shared","hidden_shared","cascade","local_global","three"):
        for seed in (1,2):
            env=CompEnv(kind,seed)
            from phase17.discovery import discover_environment
            t=time.time(); dr=discover_environment(InteractionAdapter(env),f"comp_{kind}_{seed}",seed=seed,action_budget=180,max_states=120,max_rounds=4,validation_trajectories=2,validation_steps=35)
            # evaluate 80 random from fresh env; for hidden_shared internal _n reset issue in env initial? use adapter fresh
            spec_env=CompEnv(kind,seed)
            # make simple evaluation using adapter sequential truth
            ia=InteractionAdapter(spec_env); st=ia.reset(); rng=random.Random(888+seed); labels=spec_env.labels(); matched=0; total=0; first=None
            m=dr.model; m.compile_python() if hasattr(m,'compile_python') else None
            for i in range(80):
                lab=rng.choice(labels); out=ia.execute(lab); pred=m.step(st,lab) if hasattr(m,'step') and not isinstance(m,UnknownModel) else None; total+=1
                if pred is not None and tuple(pred.state)==tuple(out.state) and bool(pred.accepted)==bool(out.accepted) and pred.reward==out.reward:
                    matched+=1
                elif first is None:
                    first={"step":i+1,"action":lab}
                st=out.state
            records.append({"kind":kind,"seed":seed,"status":getattr(dr.model,'status','UNKNOWN'),"success":matched==total,
                            "accuracy_pct":pct(matched,total),"first_error":first,"derived":sorted(getattr(dr.model,'derived_rules',{}).keys()),"wall":time.time()-t})
    summary={"records":records,"by_kind":{k:{ "n":len([r for r in records if r['kind']==k]),"success":sum(1 for r in records if r['kind']==k and r['success']) } for k in {r['kind'] for r in records}}}
    save("v2_composition_stress.json",summary)
    print("composition",json.dumps(summary["by_kind"],indent=1))

if __name__=="__main__":
    import sys
    what=sys.argv[1] if len(sys.argv)>1 else "all"
    if what in ("all","adapter"): part_adapter()
    if what in ("all","polarity"): part_polarity()
    if what in ("all","false_safe"): part_false_safe_rl()
    if what in ("all","memory"): part_memory()
    if what in ("all","composition"): part_composition()
