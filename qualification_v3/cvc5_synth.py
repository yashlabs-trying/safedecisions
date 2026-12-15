"""cvc5 SyGuS experiment: synthesize transition rules for V2 failure families."""
from __future__ import annotations
import copy, json, random, sys, time, signal, statistics
from pathlib import Path
import cvc5
from cvc5 import Kind
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qualification.bench_v2 import V2World, BenchAdapter
MAN = json.loads((ROOT / "qualification/benchmark_v2_manifest.json").read_text())
RAW = ROOT / "research/cvc5/raw"; RAW.mkdir(parents=True, exist_ok=True)

class TO(BaseException): pass
def alrm(a,b): raise TO()

def build_grammar(tm, vars_int, target_sort, include_mod, max_consts=8, depth=True):
    integer = tm.getIntegerSort(); boolean = tm.getBooleanSort()
    consts = [tm.mkInteger(c) for c in max_consts] if isinstance(max_consts, list) else [tm.mkInteger(c) for c in [0,1,-1,2]]
    # depth-bounded generic grammar: atoms E0, ops E1(over atoms), E2(over E1/atoms)
    E0 = tm.mkVar(integer, "E0"); E1 = tm.mkVar(integer, "E1"); E2 = tm.mkVar(integer, "E2")
    B0 = tm.mkVar(boolean, "B0"); B1 = tm.mkVar(boolean, "B1")
    atoms = consts + list(vars_int)
    Start = tm.mkVar(target_sort, "Start")
    g = tm.mkGrammar(list(vars_int), [Start, E0, E1, E2, B0, B1])
    g.addRules(E0, atoms)
    ops1 = [tm.mkTerm(Kind.ADD, a, b) for a in atoms[:min(len(atoms),6)] for b in atoms[:min(len(atoms),6)]]
    # too many combos; use compact recursive limited ops instead: E1 -> add/sub/mul E0 E0
    ops1 = [tm.mkTerm(Kind.ADD, E0, E0), tm.mkTerm(Kind.SUB, E0, E0), tm.mkTerm(Kind.MULT, E0, E0)]
    if include_mod:
        ops1.append(tm.mkTerm(Kind.INTS_MODULUS_TOTAL, E0, E0))
        ops1.append(tm.mkTerm(Kind.INTS_DIVISION_TOTAL, E0, E0))
    g.addRules(E1, [E0] + ops1)
    ops2 = [tm.mkTerm(Kind.ADD, E1, E0), tm.mkTerm(Kind.SUB, E1, E0), tm.mkTerm(Kind.MULT, E1, E1)]
    if include_mod:
        ops2.append(tm.mkTerm(Kind.INTS_MODULUS_TOTAL, E1, E0))
    g.addRules(E2, [E1] + ops2)
    # boolean grammar from comparisons over E0/E1/E2
    comps = []
    for E in (E0, E1, E2):
        for op in (Kind.EQUAL, Kind.DISTINCT, Kind.LT, Kind.LEQ, Kind.GT, Kind.GEQ):
            comps.append(tm.mkTerm(op, E, E))
    g.addRules(B0, [tm.mkBoolean(True), tm.mkBoolean(False)] + comps[:12])
    g.addRules(B1, [B0, tm.mkTerm(Kind.AND, B0, B0), tm.mkTerm(Kind.OR, B0, B0), tm.mkTerm(Kind.NOT, B0)])
    # conditionals
    g.addRules(E2, [tm.mkTerm(Kind.ITE, B0, E1, E0)])
    g.addRules(B1, [tm.mkTerm(Kind.ITE, B0, B0, B0)])
    if target_sort == integer:
        g.addRules(Start, [E2]); return g, Start
    else:
        g.addRules(Start, [B1]); return g, Start

def synth(examples, var_names, target_type, include_mod=False, timeout_ms=600, consts=None):
    t0=time.perf_counter()
    tm = cvc5.TermManager(); slv = cvc5.Solver(tm)
    slv.setOption("sygus", "true"); slv.setOption("incremental", "false"); slv.setLogic("ALL")
    try: slv.setOption("tlimit-per", str(timeout_ms))
    except Exception: pass
    integer=tm.getIntegerSort(); boolean=tm.getBooleanSort()
    vars_terms=[tm.mkVar(integer, n) for n in var_names]
    # constants from examples + fixed small set
    cs=set([0,1,-1,2])
    for env,y in examples:
        for v in env.values():
            if isinstance(v,(int,)) and not isinstance(v,bool): cs.add(int(v))
        if isinstance(y,int) and not isinstance(y,bool): cs.add(int(y))
    allvals=[int(x) for env,y in examples for x in list(env.values())+[y]]
    if allvals:
        cs.update({max(allvals)+1, max(allvals)+2, min(allvals)-1, min(allvals)-2})
    cs=sorted(cs, key=lambda x:(abs(x),x))[: (len(consts) if consts else 32)]
    g, target_var = build_grammar(tm, vars_terms, integer if target_type=='int' else boolean, include_mod, cs)
    f = slv.synthFun("f", vars_terms, integer if target_type=='int' else boolean, g)
    syg_vars=[slv.declareSygusVar(n, integer) for n in var_names]
    for env,y in examples[:40]:
        args=[tm.mkInteger(int(env[n])) for n in var_names]
        call=tm.mkTerm(Kind.APPLY_UF, f, *args)
        tgt=tm.mkInteger(int(y)) if target_type=='int' else tm.mkBoolean(bool(y))
        slv.addSygusConstraint(tm.mkTerm(Kind.EQUAL, call, tgt))
    try:
        signal.signal(signal.SIGALRM, alrm); signal.setitimer(signal.ITIMER_REAL, max(0.2, timeout_ms/1000.0*1.5))
        res=slv.checkSynth(); signal.setitimer(signal.ITIMER_REAL,0)
    except TO:
        signal.setitimer(signal.ITIMER_REAL,0)
        return {"ok":False,"reason":"timeout","wall_ms":(time.perf_counter()-t0)*1000}
    except Exception as e:
        signal.setitimer(signal.ITIMER_REAL,0)
        return {"ok":False,"reason":f"error:{type(e).__name__}:{e}","wall_ms":(time.perf_counter()-t0)*1000}
    wall=(time.perf_counter()-t0)*1000
    if not res.hasSolution(): return {"ok":False,"reason":"unsat","wall_ms":wall}
    try:
        sol=slv.getSynthSolutions([f])[0]
    except Exception as e:
        return {"ok":False,"reason":f"solution_error:{e}","wall_ms":wall}
    return {"ok":True,"sol":sol,"slv":slv,"tm":tm,"f":f,"var_names":var_names,"target_type":target_type,"wall_ms":wall,
            "solution_str": str(sol)}

def eval_sol(res, env):
    slv=res["slv"]; tm=res["tm"]; sol=res["sol"]; var_names=res["var_names"]; target_type=res["target_type"]
    args=[tm.mkInteger(int(env[n])) for n in var_names]
    try:
        t=slv.simplify(tm.mkTerm(Kind.APPLY_UF, sol, *args))
        s=str(t)
        if target_type=='int':
            # rational like (/ 1 2)
            if s.startswith("(/ "):
                parts=s[3:-1].split(); return int(parts[0])//int(parts[1])
            return int(float(s)) if '.' in s else int(s)
        else:
            return s in ("true","1")
    except Exception:
        return None

def gather(spec, n=300, seed=111):
    w=V2World(copy.deepcopy(spec)); w.params.pop("_draws",None); w.params["_step_n"]=0
    # random walks with resets to cover states
    rng=random.Random(seed); labels=w.labels(); rows=[]
    for ep in range(6):
        w=V2World(copy.deepcopy(spec)); w.params.pop("_draws",None); w.params["_step_n"]=0
        full=w.initial_full()
        for _ in range(n//6):
            label=rng.choice(labels); before=tuple(w.observe(full)); ns,ok=w.step(full,label)
            after=tuple(w.observe(ns if ok else full)); rows.append({"before":before,"label":label,"accepted":bool(ok),"after":after})
            if ok: full=tuple(ns)
    return rows, labels, w

def synth_env(spec, include_mod=False, timeout_ms=500, max_actions=None, cegis_rounds=2):
    from qualification.evaluate_v2 import random_schedule
    rows, labels, w = gather(spec)
    obs_len=len(w.observe(w.initial_full()))
    var_names=[f"v{i}" for i in range(obs_len)]
    if max_actions: labels=labels[:max_actions]
    by={l:[r for r in rows if r["label"]==l] for l in labels}
    stats={"solved_functions":0,"attempted":0,"timeouts":0,"unsat":0,"errors":0,"wall_ms":0.0,"cegis_rounds":0,"cegis_examples_added":0}
    rules={}
    def fit_label(label):
        rs=by.get(label,[])
        if not rs:
            rules[label]={"pre":True,"effects":{}}; return
        accepted=[r for r in rs if r["accepted"]]
        rejected=[r for r in rs if not r["accepted"]]
        if not rejected:
            pre_sol=True
        elif not accepted:
            pre_sol=False
        else:
            ex_pre=[({n:int(r["before"][i]) for i,n in enumerate(var_names)}, r["accepted"]) for r in rs]
            stats["attempted"]+=1
            pr=synth(ex_pre, var_names, "bool", include_mod=include_mod, timeout_ms=timeout_ms)
            stats["wall_ms"]+=pr.get("wall_ms",0)
            if pr.get("ok"): stats["solved_functions"]+=1; pre_sol=pr
            else:
                stats["timeouts"]+=int(pr.get("reason")=="timeout"); stats["unsat"]+=int(pr.get("reason")=="unsat"); stats["errors"]+=int(pr.get("reason","").startswith("error")); pre_sol=None
        eff_sols={}
        for i,n in enumerate(var_names):
            if not accepted: break
            vals=set(int(r["after"][i]) for r in accepted)
            if all(int(r["after"][i])==int(r["before"][i]) for r in accepted):
                eff_sols[n]={"identity":True,"sol":None}; continue
            if len(vals)==1:
                eff_sols[n]={"const":True,"sol":None,"value":next(iter(vals))}; stats["solved_functions"]+=1; continue
            ex=[({vn:int(r["before"][j]) for j,vn in enumerate(var_names)}, int(r["after"][i])) for r in accepted]
            stats["attempted"]+=1
            er=synth(ex, var_names, "int", include_mod=include_mod, timeout_ms=timeout_ms)
            stats["wall_ms"]+=er.get("wall_ms",0)
            if er.get("ok"):
                stats["solved_functions"]+=1; eff_sols[n]=er
            else:
                stats["timeouts"]+=int(er.get("reason")=="timeout"); stats["unsat"]+=int(er.get("reason")=="unsat"); stats["errors"]+=int(er.get("reason","").startswith("error")); eff_sols[n]=None
        rules[label]={"pre":pre_sol,"effects":eff_sols}
    for label in labels: fit_label(label)
    def predict(state_in,label):
        rule=rules.get(label)
        if rule is None: return tuple(state_in),False
        pre=rule["pre"]
        if pre is True: pred_ok=True
        elif pre is False: pred_ok=False
        elif isinstance(pre,dict) and pre.get("ok"): pred_ok=bool(eval_sol(pre,{vn:int(state_in[i]) for i,vn in enumerate(var_names)}))
        else: return tuple(state_in),False
        env={vn:int(state_in[i]) for i,vn in enumerate(var_names)}
        vals=list(int(x) for x in state_in)
        if pred_ok:
            for i,vn in enumerate(var_names):
                es=rule["effects"].get(vn)
                if es is None: continue
                if isinstance(es,dict) and es.get("identity"): continue
                elif isinstance(es,dict) and es.get("const"): vals[i]=es["value"]
                elif isinstance(es,dict) and "sol" in es:
                    val=eval_sol(es,env); vals[i]=val if val is not None else vals[i]
        return tuple(vals),pred_ok
    # CEGIS using fresh authorized environment probes (not held-out scoring schedule)
    for rd in range(cegis_rounds):
        probe_rows=[]
        rng=random.Random(spec["seed"]+77000+rd)
        for ep in range(3):
            ww=V2World(copy.deepcopy(spec)); ww.params.pop("_draws",None); ww.params["_step_n"]=0
            full=ww.initial_full(); st=tuple(ww.observe(full))
            for _ in range(60):
                label=rng.choice(labels); ns,ok=ww.step(full,label); exp_state=tuple(ww.observe(ns if ok else full))
                pred_state,pred_ok=predict(st,label)
                if pred_state!=exp_state or pred_ok!=bool(ok):
                    r={"before":st,"label":label,"accepted":bool(ok),"after":exp_state}
                    if r not in probe_rows: probe_rows.append(r)
                if ok: full=tuple(ns)
                st=exp_state
        if not probe_rows: break
        stats["cegis_rounds"]+=1; stats["cegis_examples_added"]+=len(probe_rows)
        affect=set()
        for r in probe_rows:
            by.setdefault(r["label"],[]).append(r); affect.add(r["label"])
        for l in affect: fit_label(l)
    # heldout evaluation
    rng=random.Random(spec["seed"]+990001); sched=[rng.choice(labels) for _ in range(80)]
    w2=V2World(copy.deepcopy(spec)); w2.params.pop("_draws",None); w2.params["_step_n"]=0
    full=w2.initial_full(); state=tuple(w2.observe(full)); matched=0; accmatched=0; first=None
    for step,label in enumerate(sched):
        ns,ok=w2.step(full,label); exp_state=tuple(w2.observe(ns if ok else full))
        pred_state,pred_ok=predict(state,label)
        if pred_state==exp_state and pred_ok==bool(ok): matched+=1
        else:
            if first is None: first={"step":step+1,"action":label,"pred_accepted":pred_ok,"true_accepted":bool(ok),"pred_state":list(pred_state),"true_state":list(exp_state)}
        if pred_ok==bool(ok): accmatched+=1
        if ok: full=tuple(ns)
        state=exp_state
    rules_json={l:{"pre": (r["pre"]["solution_str"] if isinstance(r["pre"],dict) and r["pre"].get("ok") else r["pre"]),
                   "effects":{k:(v["solution_str"] if isinstance(v,dict) and v.get("sol") is not None and not v.get("const") else (f"const:{v.get('value')}" if isinstance(v,dict) and v.get("const") else ("identity" if isinstance(v,dict) and v.get("identity") else None))) for k,v in r["effects"].items()}}
               for l,r in rules.items()}
    return {"id":spec["id"],"kind":spec["kind"],"variant":"expanded" if include_mod else "base",
            "stats":stats,"rules":rules_json,
            "heldout":{"requested":80,"matched":matched,"accuracy_pct":100*matched/80,"acceptance_matched":accmatched,"first_error":first},
            "resolved":bool(matched==80)}

if __name__=="__main__":
    # test one mod env timing
    spec=next(s for s in MAN["environments"] if s["kind"]=="mod_advance")
    print("testing",spec["id"],flush=True)
    r=synth_env(spec,include_mod=True,timeout_ms=400,max_actions=2)
    print(json.dumps(r,indent=1)[:2000])
