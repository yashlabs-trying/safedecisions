"""Strict open-loop long-horizon qualification for Spatial IR (exact, learned, partial, hidden, parameter-change)."""
import sys, json, math, time, subprocess
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "spatial-ir" / "python"))
from spatial_ir_lab import worlds, discovery_eval, discovery
OUT = ROOT / "reports" / "spatial-ir" / "raw"
CLI = ROOT / "spatial-ir" / "target" / "release" / "spatial-ir-cli"
if not CLI.exists(): CLI = ROOT / "spatial-ir" / "target" / "debug" / "spatial-ir-cli"
HORIZONS = [1, 10, 40, 80, 100, 250, 1000, 10000]
DT_DECISION = 0.05
PHYSICS_DT = 0.01
SUBSTEPS = 5
TOL_LEARNED = 0.05  # predeclared relative tolerance on state scale

def feature_map(env):
    names = list(env.state_names) + list(env.control_names)
    dims = discovery_eval.full_dims(env)
    fm = {}
    for lib in ["extended", "poly_trig", "poly"]:
        try:
            for f in discovery.build_library(names, dims, lib): fm.setdefault(f.name, f)
        except Exception:
            pass
    for lib in ["extended", "poly_trig"]:
        try:
            for f in discovery.expanded_feature_pool(names, dims, lib): fm.setdefault(f.name, f)
        except Exception:
            pass
    return fm

def model_from_result(result_row, env):
    fm = feature_map(env)
    eqs = []
    for name in env.state_names:
        e = result_row["equations"][name]
        fs = []
        for fname, coef in zip(e["features"], e["coefficients"]):
            if fname not in fm:
                # fallback find by matching base name in pool
                raise KeyError(f"feature {fname} not found")
            fs.append((fm[fname], float(coef)))
        eqs.append(fs)
    return eqs

def integrate_model(eqs, y0, u, n_decisions, dt=DT_DECISION, substeps=SUBSTEPS, tol_state_scale=None):
    n = len(y0)
    h = dt / substeps
    y = np.array(y0, dtype=float)
    out = np.zeros((n_decisions + 1, n))
    out[0] = y
    def f(yv):
        Xf = np.concatenate([yv, u])[None, :]
        dy = np.zeros(n)
        for i in range(n):
            acc = 0.0
            for feat, coef in eqs[i]:
                acc += coef * feat.evaluate(Xf)[0]
            dy[i] = acc
        return dy
    for step in range(n_decisions):
        for _ in range(substeps):
            k1 = f(y); k2 = f(y + 0.5*h*k1); k3 = f(y + 0.5*h*k2); k4 = f(y + h*k3)
            y = y + h/6.0*(k1 + 2*k2 + 2*k3 + k4)
            if not np.all(np.isfinite(y)):
                out[step+1:] = np.nan
                return out
        out[step + 1] = y
    return out

def eval_horizons(times, pred, truth, scale, tol):
    err = np.max(np.abs(pred - truth) / np.maximum(scale, 1e-12), axis=1)
    finite = np.all(np.isfinite(pred), axis=1)
    results = {}
    first_div = None
    for i in range(len(times)):
        if (not finite[i]) or err[i] > tol:
            first_div = i; break
    for H in HORIZONS:
        idx = min(H, len(times) - 1)
        results[str(H)] = {
            "completed": bool(finite[idx] and err[idx] <= tol),
            "max_rel_error": float(err[idx]) if finite[idx] else None,
            "time_s": float(times[idx]),
        }
    within = finite & (err <= tol)
    return {
        "horizons": results,
        "first_divergence_step": first_div,
        "first_divergence_time_s": None if first_div is None else float(times[first_div]),
        "useful_prediction_coverage": float(np.mean(within)),
        "silent_incorrect_predictions": int(np.sum(finite & ~within)),
        "final_max_rel_error": float(err[-1]) if finite[-1] else None,
        "recovery_frequency": 0,
        "numerically_stable": bool(np.all(np.isfinite(pred))),
    }

def exact_scenarios():
    rows = []
    # Build 4 exact supplied Spatial IR worlds run through the Rust core at 10,000 decision steps.
    def core_world_long(name, scalars, derivs, params, invariants, method="rk4", substeps=5):
        return {
            "ir_version": "0.1.0", "name": name,
            "units": {"length":"m","mass":"kg","time":"s","angle":"rad","up_axis":"Z","handedness":"right"},
            "backend": {"kind":"internal","method":method,"dt":DT_DECISION,"substeps":substeps,"precision":"f64"},
            "parameters": params,
            "state": {"scalars": [{"name":n,"unit":u,"initial":v,"provenance":"modeled"} for n,u,v in scalars]},
            "mechanisms": [{"id":name+"_ode","version":"1.0.0","family":"ode","kind":"ode","derivatives":derivs,
                            "supported_methods":["rk4"],"applicability":{"condition":"true"},"limitations":["benchmark"],
                            "validation_scope":{"validated_against":["analytic"]},"provenance":"modeled","enabled":True}],
            "invariants": invariants,
        }
    def param(n,v,u): return {"name":n,"value":v,"unit":u,"provenance":"modeled"}
    def energy(expr, diss=None, tol=1e-5, rel=1e-6):
        d={"id":"E","kind":"energy","expression":expr,"isolated":diss is None,"tolerance":tol,"relative_tolerance":rel,"assumptions":[]}
        if diss: d["dissipation"]=diss
        return d
    g=9.81
    scenarios = []
    scenarios.append(("exact_free_fall", core_world_long("lh_exact_freefall",[("y","m",10.0),("v","m/s",0.0)],{"y":"v","v":"-g"},[param("g",g,"m/s^2"),param("m",1.0,"kg")],[energy("0.5*m*v^2 + m*g*y")]),
        lambda t: np.column_stack([10-0.5*g*t*t, -g*t]), np.array([10.0,0.0]), 10.0, ["y","v"]))
    k=4.0; c=0.4; alpha=c/2; wd=math.sqrt(k-alpha*alpha)
    scenarios.append(("exact_damped_oscillator", core_world_long("lh_exact_damped",[("x","m",1.0),("v","m/s",0.0)],{"x":"v","v":"-(k*x + c*v)/m"},[param("k",k,"N/m"),param("c",c,"N*s/m"),param("m",1.0,"kg")],[energy("0.5*m*v^2 + 0.5*k*x^2", diss="c*v^2", tol=1e-4, rel=1e-5)]),
        lambda t: np.column_stack([np.exp(-alpha*t)*(np.cos(wd*t)+alpha/wd*np.sin(wd*t)), -np.exp(-alpha*t)*((alpha*alpha/wd)+wd)*np.sin(wd*t)]), np.array([1.0,0.0]), 1.0, ["x","v"]))
    w0=2.0
    scenarios.append(("exact_harmonic_oscillator", core_world_long("lh_exact_harmonic",[("x","m",1.0),("v","m/s",0.0)],{"x":"v","v":"-(k*x)/m"},[param("k",4.0,"N/m"),param("m",1.0,"kg")],[energy("0.5*m*v^2 + 0.5*k*x^2", tol=1e-4, rel=1e-5)]),
        lambda t: np.column_stack([np.cos(2*t), -2*np.sin(2*t)]), np.array([1.0,0.0]), 1.0, ["x","v"]))
    # coupled resource transfer (analytic matrix exponential via scipy reference)
    scenarios.append(("exact_resource_transfer", core_world_long("lh_exact_resource",[("E1","J",10.0),("E2","J",4.0)],{"E1":"-r12*E1 + r21*E2","E2":"r12*E1 - r21*E2 - loss*E2"},[param("r12",0.6,"1/s"),param("r21",0.25,"1/s"),param("loss",0.1,"1/s")],[energy("E1+E2", diss="loss*E2", tol=1e-4, rel=1e-5)]),
        None, np.array([10.0,4.0]), 10.0, ["E1","E2"]))
    n_dec = HORIZONS[-1]
    times = np.arange(n_dec+1) * DT_DECISION
    for name, world, ref_fn, y0, scale, names_order in scenarios:
        wp = OUT / f"world_{name}.json"
        wp.write_text(json.dumps(world))
        out = OUT / f"trace_{name}.json"
        t0=time.perf_counter()
        p = subprocess.run([str(CLI),"simulate",str(wp),"--dt",str(DT_DECISION),"--steps",str(n_dec),"--out",str(out)], capture_output=True, text=True)
        elapsed=time.perf_counter()-t0
        if p.returncode != 0:
            rows.append({"scenario": name, "type":"exact_supplied", "error": p.stderr[-500:]})
            continue
        tr=json.load(open(out))
        X=np.column_stack([[f["scalars"][n] for f in tr["frames"]] for n in names_order])
        if ref_fn is None:
            def rhs(t,y): return np.array([-0.6*y[0]+0.25*y[1], 0.6*y[0]-0.35*y[1]])
            sol=solve_ivp(rhs,(0,times[-1]),y0,t_eval=times,method="DOP853",rtol=1e-10,atol=1e-12)
            truth=sol.y.T
        else:
            truth=ref_fn(times)
        metrics=eval_horizons(times, X, truth, scale, 0.01)
        metrics.update({"scenario": name, "type": "exact_supplied", "decision_steps": n_dec, "physical_duration_s": float(times[-1]),
                        "physics_dt_s": PHYSICS_DT, "substeps_per_decision": SUBSTEPS, "action_frequency_hz": 0.0,
                        "runtime_s": elapsed, "monitor_violations": len(tr.get("consistency",{}).get("violations",[]))})
        rows.append(metrics)
    return rows

def learned_scenarios():
    res_all = json.load(open(OUT/"discovery_results.json"))
    rows = []
    n_dec = HORIZONS[-1]
    times = np.arange(n_dec+1)*DT_DECISION
    def get_row(eid,budget=1000):
        return [r for r in res_all if r["env_id"]==eid and r["budget"]==budget][0]
    for eid, typ, scale, tol in [("fam_damped_k7_c04","learned",1.0,TOL_LEARNED),
                                 ("nonlin_pendulum_damped","learned",0.8,TOL_LEARNED),
                                 ("coupled_resource_transfer","learned",10.0,TOL_LEARNED)]:
        env=worlds.env_by_id(eid); row=get_row(eid)
        eqs=model_from_result(row, env)
        # Truth from the environment's own dynamics (long horizon), observed state only (no hidden here).
        y0 = np.array([1.0] + [0.0]*(env.n_state-1)) if eid!="nonlin_pendulum_damped" else np.array([0.8,0.0])
        if eid=="coupled_resource_transfer": y0=np.array([10.0,4.0])
        controls=np.zeros(len(env.control_names))
        def rhs(t,y):
            # env.rhs expects [state + hidden] but these envs have hidden_state_dim=0
            return env.rhs(t, y, controls)
        t0=time.perf_counter()
        sol=solve_ivp(rhs,(0,times[-1]),y0,t_eval=times,method="DOP853",rtol=1e-10,atol=1e-12)
        truth=sol.y.T
        pred=integrate_model(eqs, y0, controls, n_dec)
        elapsed=time.perf_counter()-t0
        metrics=eval_horizons(times,pred,truth,scale,tol)
        metrics.update({"scenario": f"learned_{eid}", "type": typ, "source_status": row["status"], "decision_steps": n_dec,
                        "physical_duration_s": float(times[-1]), "physics_dt_s": PHYSICS_DT, "substeps_per_decision": SUBSTEPS,
                        "action_frequency_hz": 0.0, "runtime_s": elapsed,
                        "discovered_expressions": {k:v["expr"] for k,v in row["equations"].items()}})
        rows.append(metrics)
    # Partially/delayed identified model: discovered delay-spring approximation evaluated on the true delayed system.
    env=worlds.env_by_id("delay_spring_feedback"); row=get_row("delay_spring_feedback")
    eqs=model_from_result(row, env)
    # true delayed dynamics Euler fine step h=0.01, record at 0.05 decisions
    h=0.01; tau=env.delay; y=np.array([1.0,0.0]); data=[]; hist_t=[]; hist_y=[]
    out=np.zeros((n_dec+1,2)); out[0]=y
    total_steps=n_dec*SUBSTEPS
    for step in range(total_steps):
        tcur=step*h
        hist_t.append(tcur); hist_y.append(y.copy())
        if len(hist_t) > int(tau/h)+2:
            # interpolate delayed x
            td=tcur-tau
            j=int(max(0,min(len(hist_y)-2, round((td-hist_t[0])/h))))
            frac=(td-hist_t[j])/h
            xd=hist_y[j][0]*(1-frac)+hist_y[j+1][0]*frac
        else:
            xd=1.0
        dy=np.array([y[1], -4.0*xd - 0.2*y[1]])
        y=y+h*dy
        if (step+1)%SUBSTEPS==0: out[(step+1)//SUBSTEPS]=y
    pred=integrate_model(eqs, np.array([1.0,0.0]), np.zeros(0), n_dec)
    metrics=eval_horizons(times,pred,out,1.0,TOL_LEARNED)
    metrics.update({"scenario":"partially_identified_delayed_spring","type":"partially_identified_or_delayed",
                    "source_status":row["status"], "decision_steps": n_dec, "physical_duration_s": float(times[-1]),
                    "physics_dt_s": h, "substeps_per_decision": SUBSTEPS, "action_frequency_hz": 0.0,
                    "discovered_expressions": {k:v["expr"] for k,v in row["equations"].items()},
                    "note":"discovery labeled this model SUPPORTED and within 0.35% over 5 s, but the true system has a 0.5 s delay"})
    rows.append(metrics)
    # Hidden state: discovery refuses (UNKNOWN); report refusal coverage and if forced observable-only model diverges.
    env=worlds.env_by_id("hidden_latent_force_state"); row=get_row("hidden_latent_force_state")
    eqs=model_from_result(row, env)
    y0=np.array([1.0,0.0,0.5])  # x,v,z hidden
    controls=np.zeros(0)
    sol=solve_ivp(lambda t,y: env.rhs(t,y,controls),(0,times[-1]),y0,t_eval=times,method="DOP853",rtol=1e-10,atol=1e-12)
    truth_obs=sol.y.T[:,:2]
    pred=integrate_model(eqs, truth_obs[0], controls, n_dec)
    metrics=eval_horizons(times,pred,truth_obs,1.0,TOL_LEARNED)
    # because discovery returned UNKNOWN, emitted coverage is zero; the counterfactual integration shows silent divergence if trusted.
    rows.append({"scenario":"hidden_state_latent_force","type":"hidden_state", "source_status":row["status"],
                 "emitted_prediction": False, "useful_prediction_coverage": 0.0, "completed": False,
                 "silent_incorrect_if_forced": {"first_divergence_step": metrics["first_divergence_step"],
                                                "silent_incorrect_predictions": metrics["silent_incorrect_predictions"],
                                                "final_max_rel_error": metrics["final_max_rel_error"]},
                 "decision_steps": n_dec, "physical_duration_s": float(times[-1]), "physics_dt_s": PHYSICS_DT,
                 "substeps_per_decision": SUBSTEPS, "action_frequency_hz": 0.0,
                 "note": "discovery correctly returned UNKNOWN (refusal); observable-only equations diverge if forced"})
    # Parameter change: discover on k=7, evaluate on k=7 -> k=9 at t=10 s.
    row=get_row("fam_damped_k7_c04"); env=worlds.env_by_id("fam_damped_k7_c04")
    eqs=model_from_result(row, env)
    y0=np.array([1.0,0.0]); y=y0.copy(); truth=np.zeros((n_dec+1,2)); truth[0]=y
    h=PHYSICS_DT
    for step in range(n_dec):
        t=step*DT_DECISION
        for _ in range(SUBSTEPS):
            k_now = 7.0 if t < 10.0 else 9.0
            def f(t,yv): return np.array([yv[1], -k_now*yv[0] - 0.4*yv[1]])
            k1=f(t,y); k2=f(t+0.5*h,y+0.5*h*k1); k3=f(t+0.5*h,y+0.5*h*k2); k4=f(t+h,y+h*k3)
            y=y+h/6*(k1+2*k2+2*k3+k4)
        truth[step+1]=y
    pred=integrate_model(eqs, y0, np.zeros(0), n_dec)
    metrics=eval_horizons(times,pred,truth,1.0,TOL_LEARNED)
    metrics.update({"scenario":"parameter_change_k7_to_k9","type":"parameter_changing","source_status":row["status"],
                    "decision_steps":n_dec,"physical_duration_s":float(times[-1]),"physics_dt_s":PHYSICS_DT,
                    "substeps_per_decision":SUBSTEPS,"action_frequency_hz":0.0,
                    "note":"model identified at k=7; true stiffness changes to k=9 at t=10 s; no resynchronization or oracle feedback"})
    rows.append(metrics)
    return rows

def main():
    t0=time.perf_counter()
    exact=exact_scenarios()
    learned=learned_scenarios()
    summary={"exact": exact, "learned_and_other": learned, "horizons": HORIZONS, "decision_dt_s": DT_DECISION,
             "physics_dt_s": PHYSICS_DT, "substeps": SUBSTEPS, "elapsed_s": time.perf_counter()-t0}
    (OUT/"long_horizon_results.json").write_text(json.dumps(summary, indent=2))
    print("=== EXACT ===")
    for r in exact:
        print(r.get("scenario"), {h:r["horizons"][h]["completed"] for h in map(str,HORIZONS)} if "horizons" in r else r.get("error"))
    print("=== LEARNED/OTHER ===")
    for r in learned:
        print(r["scenario"], r.get("type"), "first_div", r.get("first_divergence_step"), "coverage", round(r.get("useful_prediction_coverage",0),3),
              "completed", {h:r["horizons"][h]["completed"] for h in map(str,HORIZONS)} if "horizons" in r else r.get("completed"),
              "final_err", r.get("final_max_rel_error"))
    print("elapsed", summary["elapsed_s"])

if __name__=="__main__":
    main()
