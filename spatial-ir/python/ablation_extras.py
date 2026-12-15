"""Additional ablations: PySINDy comparison, parameter-fitting baseline, feature-expansion cost, mechanism-memory cache."""
import sys, json, time, math
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"spatial-ir"/"python"))
from spatial_ir_lab import worlds, discovery_eval, discovery
OUT = ROOT/"reports"/"spatial-ir"/"raw"

def pysindy_compare():
    import pysindy as ps
    env_ids = ["fam_freefall_g3","fam_damped_k7_c04","fam_harmonic_k12","comb_spring_gravity","comb_damped_drive","ctrl_double_integrator","coupled_resource_transfer","coupled_thermal"]
    rows=[]
    for eid in env_ids:
        env=worlds.env_by_id(eid)
        trajs,info=discovery_eval.make_budget_data(env,1000)
        xs=[]; ts=[]; us=[]
        for tr in trajs:
            xs.append(tr.X); ts.append(tr.t)
            if tr.U is not None: us.append(tr.U)
        t0=time.perf_counter()
        try:
            model=ps.SINDy(feature_library=ps.PolynomialLibrary(degree=2, include_bias=True),
                           optimizer=ps.STLSQ(threshold=0.05, alpha=1e-8),
                           differentiation_method=ps.FiniteDifference())
            if us:
                model.fit(xs, ts, u=us)
            else:
                model.fit(xs, ts)
            el=time.perf_counter()-t0
            eqs=model.equations()
            # derivative validation error on heldout using finite differences
            held=discovery_eval.heldout_trajs(env,4)
            # PySINDy custom feature eval: polynomial degree 2 with include_bias over state+control
            def poly_features(Xfull):
                cols=[np.ones(Xfull.shape[0])]
                d=Xfull.shape[1]
                for i in range(d): cols.append(Xfull[:,i])
                for i in range(d):
                    for j in range(i,d): cols.append(Xfull[:,i]*Xfull[:,j])
                return np.column_stack(cols)
            coef=np.array(model.coefficients())  # shape (n_targets, n_features)
            errs=[]
            for tr in held:
                Xf=np.hstack([tr.X,tr.U]) if tr.U is not None else tr.X
                dX=discovery.estimate_derivatives_fd([tr], smooth=False, window=11)[0]
                pred=poly_features(Xf)@coef.T
                for ti in range(env.n_state):
                    sc=max(float(np.sqrt(np.mean(dX[:,ti]**2))),1e-12)
                    errs.append(float(np.sqrt(np.mean((pred[:,ti]-dX[:,ti])**2))/sc))
            rows.append({"env":eid,"status":"SUPPORTED","equations":eqs,"elapsed_s":el,"heldout_derivative_nrmse":max(errs) if errs else None})
        except Exception as exc:
            rows.append({"env":eid,"status":"FAILED","error":str(exc),"elapsed_s":time.perf_counter()-t0})
    # our discovery results for same envs at budget 1000
    res_all=json.load(open(OUT/"discovery_results.json"))
    for r in rows:
        ours=[x for x in res_all if x["env_id"]==r["env"] and x["budget"]==1000][0]
        r["our_status"]=ours["status"]; r["our_outcome"]=ours["outcome"]; r["our_equations"]={k:v["expr"] for k,v in ours["equations"].items()}
    return rows

def parameter_fit_baseline():
    """Baseline: true structure supplied, only coefficients fitted from data (parameter estimation, not discovery)."""
    env_ids=["fam_freefall_g3","fam_damped_k7_c04","fam_harmonic_k12","comb_spring_gravity","comb_damped_drive","ctrl_double_integrator","coupled_resource_transfer"]
    rows=[]
    for eid in env_ids:
        env=worlds.env_by_id(eid)
        trajs,info=discovery_eval.make_budget_data(env,1000)
        # true structure monomial basis manually derived from env true feature terms by matching library base names
        # Here we approximate supplied-structure fitting by fitting the true support (evaluator knows truth).
        names=list(env.state_names)+list(env.control_names)
        dims=discovery_eval.full_dims(env)
        feats=discovery.build_library(names,dims,"poly_trig")
        true_feats={}
        for ti,name in enumerate(env.state_names):
            terms=env.true_feature_terms.get(name,[])
            fs=[]
            for term in terms:
                # normalize term names to library feature names
                nm=term
                if nm=="x^2": nm="x*x"
                if nm=="v*abs(v)": nm="abs(v)*v"
                match=[f for f in feats if f.name==nm or f.expr==nm]
                if match: fs.append(match[0])
                elif term.isdigit(): pass
            if not fs:
                # constant feature
                fs=[f for f in feats if f.name=="1"]
            true_feats[ti]=fs
        # fit coefficients on all training windows via weak form for each target using only true features
        errs=[]
        for ti,name in enumerate(env.state_names):
            fs=true_feats[ti]
            A,y=discovery.weak_form_system(trajs[:3],fs,ti)
            coef,*_=np.linalg.lstsq(A,y,rcond=None)
            # validation on trajectory 4
            Av,yv=discovery.weak_form_system(trajs[3:],fs,ti)
            scale=max(float(np.sqrt(np.mean(yv**2))),1e-12)
            errs.append(float(np.sqrt(np.mean((Av@coef-yv)**2))/scale))
        rows.append({"env":eid,"supplied_structure_val_nrmse_max":max(errs),"note":"structure supplied by evaluator; coefficient estimation only"})
    return rows

def expansion_ablation():
    res_all=json.load(open(OUT/"discovery_results.json"))
    expansion_envs=[r for r in res_all if r["budget"]==1000 and (r["expected_expansion_only"] or r["env_id"] in ("nonlin_cubic_spring","outside_angle_sin_product","outside_exp_damping","comb_spring_quaddrag"))]
    rows=[]
    for r in expansion_envs:
        env=worlds.env_by_id(r["env_id"])
        t0=time.perf_counter(); r_off=discovery_eval.evaluate_env(env,1000,allow_expansion=False); off_t=time.perf_counter()-t0
        rows.append({"env":r["env_id"],"with_expansion_outcome":r["outcome"],"with_expansion_status":r["status"],"with_expansion_expanded":r["expanded"],
                     "without_expansion_outcome":r_off["outcome"],"without_expansion_status":r_off["status"],"with_expansion_s":r["total_elapsed_s"],"without_expansion_s":off_t})
    return rows

def memory_cache_ablation():
    """Same damped-oscillator structure, varying (k,c) parameters: cold discovery vs cached-structure coefficient fit."""
    dims={"x":discovery.D_L,"v":discovery.D_V}
    tdims={"x":discovery.D_V,"v":discovery.D_ACC}
    lib="poly_trig"
    kc_pairs=[(7.0,0.4),(4.0,0.8),(9.0,0.2),(5.0,1.2),(3.0,0.5),(12.0,0.6),(6.0,0.1),(8.0,1.0)]
    # Permanent memory learned from first environment at budget 1000: discover structure once.
    def make_trajs(k,c,n_trajs,seed=5):
        env=worlds.env_by_id("fam_damped_k7_c04")
        rng=np.random.default_rng(seed)
        trajs=[]
        times=np.linspace(0,5,201)
        from scipy.integrate import solve_ivp
        for m in range(n_trajs):
            y0=np.array([rng.uniform(0.5,1.5), rng.uniform(-1,1)])
            sol=solve_ivp(lambda t,y: np.array([y[1], -k*y[0]-c*y[1]]),(0,5),y0,t_eval=times,method="RK45",rtol=1e-9,atol=1e-11)
            trajs.append(discovery.TrajectoryData(t=times.copy(),X=sol.y.T,U=None))
        return trajs
    # cache structure: features [v] for x and [x,v] for v (discovered from first high-data environment)
    cached_feats={"x":["v"],"v":["x","v"]}
    all_features=discovery.build_library(["x","v"],dims,lib)
    fmap={f.name:f for f in all_features}
    def eval_eqs(eqs, held):
        errs=[]
        for tr in held:
            feats=[eqs["x"].features,eqs["v"].features]; cs=[eqs["x"].coefficients,eqs["v"].coefficients]
            yv=tr.X[0].copy(); pred=np.zeros_like(tr.X); pred[0]=yv; h=tr.t[1]-tr.t[0]
            def f(yv):
                X=yv[None,:]
                return np.array([sum(cc*fe.evaluate(X)[0] for cc,fe in zip(cs[i],feats[i])) for i in range(2)])
            for j in range(len(tr.t)-1):
                k1=f(yv); k2=f(yv+0.5*h*k1); k3=f(yv+0.5*h*k2); k4=f(yv+h*k3); yv=yv+h/6*(k1+2*k2+2*k3+k4); pred[j+1]=yv
            errs.append(float(np.max(np.abs(pred-tr.X)/np.maximum(1.0,np.ptp(tr.X,axis=0)))))
        return max(errs)
    rows=[]
    for k,c in kc_pairs:
        row={"k":k,"c":c}
        for budget,label in [(50,"budget50"),(100,"budget100"),(250,"budget250")]:
            samples_per=max(6,min(201,budget//3)); n_trajs=max(2,min(20,budget//samples_per))
            trajs=make_trajs(k,c,n_trajs,seed=int(k*10+c*100))
            t0=time.perf_counter()
            cold=discovery.discover_system(trajs,["x","v"],{"x":"m","v":"m/s"},dims,tdims,library=lib,derivative_method="weak",noise_estimate=None,noise_floor=0.01,allow_expansion=False,rng=np.random.default_rng(1))
            cold_t=time.perf_counter()-t0
            held=make_trajs(k,c,2,seed=99991)
            cold_err=eval_eqs(cold.equations, held) if cold.status=="SUPPORTED" else None
            # cached: fit coefficients using cached feature support via weak form on train split (last trajectory validation-free)
            train=trajs[:-1] if len(trajs)>1 else trajs
            t1=time.perf_counter()
            eqs={}
            ok=True
            for ti,name in enumerate(["x","v"]):
                fs=[fmap[n] for n in cached_feats[name] if n in fmap]
                try:
                    A,y=discovery.weak_form_system(train,fs,ti)
                    coef,*_=np.linalg.lstsq(A,y,rcond=None)
                    eq=discovery.DiscoveredEquation(target=name,features=fs,coefficients=coef,selected_indices=list(range(len(fs))),
                        expr=" + ".join(f"{cc:.12g}*{ff.expr}" for cc,ff in zip(coef,fs)),coefficient_units=[],diagnostics={})
                    eqs[name]=eq
                except Exception:
                    ok=False
            cache_t=time.perf_counter()-t1
            cache_err=eval_eqs(eqs,held) if ok else None
            row[label]={"cold_success":cold.status=="SUPPORTED" and (cold_err is not None and cold_err<=0.05),"cold_err":cold_err,"cold_time_s":cold_t,
                        "cached_err":cache_err,"cached_success":cache_err is not None and cache_err<=0.05,"cached_time_s":cache_t,
                        "observations":len(trajs), "samples_per_traj":samples_per}
        rows.append(row)
    # summarize success counts per budget
    summary={}
    for label in ["budget50","budget100","budget250"]:
        summary[label]={"cold_successes":sum(1 for r in rows if r[label]["cold_success"]),"cached_successes":sum(1 for r in rows if r[label]["cached_success"]),"n":len(rows),
                        "mean_cold_time_s":np.mean([r[label]["cold_time_s"] for r in rows]),"mean_cached_time_s":np.mean([r[label]["cached_time_s"] for r in rows])}
    return {"rows":rows,"summary":summary}

def main():
    out={}
    out["pysindy_comparison"]=pysindy_compare()
    out["parameter_fit_baseline"]=parameter_fit_baseline()
    out["expansion_ablation"]=expansion_ablation()
    out["memory_cache_ablation"]=memory_cache_ablation()
    (OUT/"ablation_extras_results.json").write_text(json.dumps(out,indent=2))
    print("PySINDy rows:")
    for r in out["pysindy_comparison"]:
        print(r["env"], r["status"], r.get("heldout_derivative_nrmse"), r["our_outcome"], list(r.get("equations",[""]) )[:1] if isinstance(r.get("equations"),list) else "")
    print("param fit:", [(r["env"], round(r["supplied_structure_val_nrmse_max"],4)) for r in out["parameter_fit_baseline"]])
    print("expansion:", [(r["env"], r["with_expansion_outcome"], r["without_expansion_outcome"]) for r in out["expansion_ablation"]])
    print("memory summary:", json.dumps(out["memory_cache_ablation"]["summary"], indent=1))

if __name__=="__main__":
    main()
