"""Hidden physical-state investigations separate from parameter estimation."""
from __future__ import annotations
import numpy as np, math, time
from typing import Dict, List, Tuple, Optional
from scipy.optimize import least_squares
from . import discovery, discovery_eval, worlds
from .discovery import TrajectoryData, build_library, weak_form_system, _eval_feats
from .worlds import EnvSpec, simulate_env


def weak_window_data(tr: TrajectoryData, window_s: float = 1.0, stride_s: float = 0.25):
    t = tr.t; T = len(t); dt = float(np.median(np.diff(t)))
    L = max(8, int(round(window_s / dt))); stride = max(1, int(round(stride_s / dt)))
    if L >= T: L = T - 1
    out = []
    if L < 4: return out
    for start in range(0, T - L, stride):
        tt = t[start:start + L + 1]
        mid = 0.5 * (tt[0] + tt[-1]); half = 0.5 * (tt[-1] - tt[0])
        s = (tt - mid) / half
        phi = (1.0 - s ** 2) ** 3
        dphi = (-6.0 * s * (1.0 - s ** 2) ** 2) / half
        out.append((tt, phi, dphi))
    return out


def state_conflict_stat(trajs: List[TrajectoryData], state_names: List[str]) -> dict:
    """Detect whether identical observed states have different observed derivatives."""
    has_controls = all(t.U is not None for t in trajs)
    X = np.vstack([np.hstack([t.X, t.U]) if (has_controls and t.U is not None) else t.X for t in trajs])
    dX = np.vstack(discovery.estimate_derivatives_fd(trajs, smooth=True, window=11))
    keys = np.round(X, 2)
    buckets: Dict[tuple, List[np.ndarray]] = {}
    for k, dv in zip(keys, dX):
        buckets.setdefault(tuple(k.tolist()), []).append(dv)
    conflicts = []
    for vs in buckets.values():
        if len(vs) >= 2:
            arr = np.array(vs)
            conflicts.append(float(np.max(np.std(arr, axis=0))))
    scale = float(np.sqrt(np.mean(dX ** 2))) + 1e-12
    return {
        "n_observed": int(len(X)),
        "n_conflicting_state_buckets": int(sum(1 for v in buckets.values() if len(v) >= 2)),
        "max_conflict_abs": max(conflicts) if conflicts else 0.0,
        "conflict_ratio": (max(conflicts) / scale) if conflicts else 0.0,
    }


def _latent_basis(tr: TrajectoryData, a: float, window_s=1.0, stride_s=0.25) -> np.ndarray:
    """Weak integral of z(t)=exp(a*(t-t0)) against test function for each window."""
    vals = []
    for tt, phi, dphi in weak_window_data(tr, window_s, stride_s):
        z = np.exp(a * (tt - tt[0]))
        vals.append(float(np.trapezoid(phi * z, tt)))
    return np.asarray(vals)


def fit_linear_latent_force(env: EnvSpec, budget: int = 1000, window_s=1.0, stride_s=0.25) -> dict:
    """Fit observed linear acceleration model plus one exponentially-decaying latent force state z.

    Observed model:  dv/dt = c0 + cx*x + cv*v + c_z*z,  dz/dt = a*z.
    Hidden initial condition z0 is estimated per trajectory; parameters are shared.
    """
    trajs, info = discovery_eval.make_budget_data(env, budget)
    if len(trajs) < 2:
        return {"env": env.id, "status": "insufficient_data"}
    # Use 3/4 train, last trajectory validation.
    train, val = trajs[:-1], [trajs[-1]]
    def base_system(trs):
        feats = build_library(env.state_names, discovery_eval.full_dims(env), "poly_trig")
        A, y = weak_form_system(trs, feats, 1)
        return A, y, feats
    A_tr, y_tr, feats = base_system(train)
    A_va, y_va, _ = base_system(val)
    base_coef, *_ = np.linalg.lstsq(A_tr, y_tr, rcond=None)
    base_train_rmse = float(np.sqrt(np.mean((A_tr @ base_coef - y_tr) ** 2)))
    base_val_rmse = float(np.sqrt(np.mean((A_va @ base_coef - y_va) ** 2)))
    y_scale = max(float(np.sqrt(np.mean(y_va ** 2))), 1e-12)
    # Per-train-trajectory weak systems for latent terms.
    win_counts = []
    A_list, y_list = [], []
    tr_offsets = []
    for tr in train:
        A_i, y_i = weak_form_system([tr], feats, 1)
        tr_offsets.append((A_i, y_i))
        win_counts.append((len(y_i), tr))
    n_base = A_tr.shape[1]
    n_train = len(train)
    # Parameter vector: [base_coef_copy(n_base), c_z, a, z0_0..z0_{n-1}]
    p0 = np.concatenate([base_coef, [0.2, -0.3], np.full(n_train, 0.5)])
    # Scale residual: include base equations too, but base coefficients are shared; for simplicity
    # keep base coeffs free and fit all jointly, with the latent term acting on the v-equation windows.
    def residuals(p):
        bc = p[:n_base]; cz = p[n_base]; a = p[n_base + 1]; z0s = p[n_base + 2:]
        res = []
        for idx, (A_i, y_i) in enumerate(tr_offsets):
            basis = _latent_basis(win_counts[idx][1], a, window_s, stride_s)
            if len(basis) != len(y_i):
                # window counts can differ by one due to remaining fraction; trim to common length
                m = min(len(basis), len(y_i))
                basis = basis[:m]; A_use = A_i[:m]; y_use = y_i[:m]
            else:
                A_use, y_use = A_i, y_i
            pred = A_use @ bc + cz * z0s[idx] * basis
            res.append(pred - y_use)
        return np.concatenate(res)
    try:
        sol = least_squares(residuals, p0, method="trf", max_nfev=400, xtol=1e-10, ftol=1e-10)
    except Exception as exc:
        return {"env": env.id, "status": "optimization_failure", "error": str(exc)}
    p = sol.x
    bc = p[:n_base]; cz = p[n_base]; a = p[n_base + 1]; z0s = p[n_base + 2:]
    train_rmse = float(np.sqrt(np.mean(sol.fun ** 2)))
    # Validation: estimate z0 from validation weak residual given fitted base coefficients.
    def val_pred_and_resid():
        basis_list, A_list_v, y_list_v = [], [], []
        for tr in val:
            A_i, y_i = weak_form_system([tr], feats, 1)
            basis = _latent_basis(tr, a, window_s, stride_s)
            m = min(len(basis), len(y_i))
            basis_list.append(basis[:m]); A_list_v.append(A_i[:m]); y_list_v.append(y_i[:m])
        # estimate z0 by least squares on validation residual
        num = 0.0; den = 0.0
        for basis, A_i, y_i in zip(basis_list, A_list_v, y_list_v):
            r = y_i - A_i @ bc
            num += float(np.dot(r, cz * basis)); den += float(np.dot(cz * basis, cz * basis))
        z0v = num / den if den > 1e-14 else 0.0
        res = []
        for basis, A_i, y_i in zip(basis_list, A_list_v, y_list_v):
            res.append(A_i @ bc + cz * z0v * basis - y_i)
        return float(np.sqrt(np.mean(np.concatenate(res) ** 2))), z0v
    val_rmse, z0_val = val_pred_and_resid()
    improvement = 1.0 - val_rmse / max(base_val_rmse, 1e-12)
    base_relative = base_val_rmse / y_scale
    # Interpret coefficients (base library order is documented: 1, x, v, x*x, x*v, v*v ...)
    names = [f.name for f in feats]
    coef_map = {n: float(c) for n, c in zip(names, bc) if abs(c) > 1e-8}
    accepted = improvement > 0.3 and cz != 0.0 and base_relative > 0.02
    return {
        "env": env.id, "status": ("latent_mode_detected_parameters_uncertain" if accepted else "not_identified"),
        "base_val_relative_rmse": base_relative,
        "data": info, "base_val_rmse": base_val_rmse, "latent_val_rmse": val_rmse,
        "base_train_rmse": base_train_rmse, "latent_train_rmse": train_rmse,
        "val_improvement_fraction": improvement, "n_latent_state_dim": 1,
        "latent_parameters": {"c_z": float(cz), "decay_a": float(a), "z0_val_estimate": float(z0_val)},
        "observed_terms": coef_map,
        "n_validation_windows": int(sum(len(weak_window_data(t, window_s, stride_s)) for t in val)),
    }


def recover_hidden_velocity(env_id: str = "hidden_unobserved_velocity", budget: int = 1000) -> dict:
    env = worlds.env_by_id(env_id)
    trajs, info = discovery_eval.make_budget_data(env, budget)
    # State augmentation: estimate v = dx/dt from observed x (Savitzky-Golay or central diff).
    aug = []
    for tr in trajs:
        t = tr.t; x = tr.X[:, 0]
        if len(t) >= 11:
            v = discovery.savgol_filter(x, 11, 3, deriv=1, delta=float(np.median(np.diff(t))))
        else:
            v = np.gradient(x, t)
        aug.append(TrajectoryData(t=t, X=np.column_stack([x, v]), U=tr.U, meta=tr.meta))
    dims = {"x": discovery.D_L, "v": discovery.D_V}
    tdims = {"x": discovery.D_V, "v": discovery.D_ACC}
    res = discovery.discover_system(aug, ["x", "v"], {"x": "m", "v": "m/s"}, dims, tdims,
                                    library="extended", derivative_method="weak", noise_estimate=None,
                                    noise_floor=0.03, allow_expansion=True, rng=np.random.default_rng(7))
    # Evaluate on held-out positions: true system full state is [x,v], observed x only.
    # Held-out initial velocity is estimated from the first two noisy-free observed samples.
    held = discovery_eval.heldout_trajs(env, 4)
    errs = []
    for tr in held:
        t = tr.t; x_true = tr.X[:, 0]
        v0 = (x_true[1] - x_true[0]) / (t[1] - t[0])
        # Integrate augmented discovered model.
        y = np.array([x_true[0], v0])
        h = t[1] - t[0]
        pred = np.zeros_like(x_true); pred[0] = y[0]
        def f(yv):
            Xf = yv[None, :]
            dy = np.zeros(2)
            for i, name in enumerate(["x", "v"]):
                eq = res.equations[name]
                vals = np.array([feat.evaluate(Xf)[0] for feat in eq.features]) if eq.features else np.zeros(0)
                dy[i] = float(vals @ eq.coefficients) if len(vals) else 0.0
            return dy
        for k in range(len(t) - 1):
            k1 = f(y); k2 = f(y + 0.5 * h * k1); k3 = f(y + 0.5 * h * k2); k4 = f(y + h * k3)
            y = y + h / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
            pred[k + 1] = y[0]
        errs.append(float(np.max(np.abs(pred - x_true)) / max(1.0, np.ptp(x_true))))
    max_err = max(errs)
    return {
        "env": env.id, "status": "recovered_by_state_augmentation" if res.status == "SUPPORTED" and max_err <= 0.05 else "failed",
        "discovery_status": res.status, "equations": {k: v.expr for k, v in res.equations.items()},
        "heldout_position_max_relative_error": max_err, "data": info,
        "note": "velocity is a hidden state variable; finite-difference state augmentation recovers it from dx/dt",
    }


def estimate_hidden_mass_parameter(budget: int = 1000) -> dict:
    env = worlds.env_by_id("hidden_mass_parameter")
    trajs, info = discovery_eval.make_budget_data(env, budget)
    res = discovery.discover_system(trajs, env.state_names, env.state_units, discovery_eval.full_dims(env),
                                    env.target_dims, control_names=env.control_names, control_units=env.control_units,
                                    library="poly_trig", derivative_method="weak", noise_estimate=None,
                                    noise_floor=0.02, allow_expansion=False, rng=np.random.default_rng(3))
    eq = res.equations["v"]
    coeffs = {f.name: float(c) for f, c in zip(eq.features, eq.coefficients)}
    aF = coeffs.get("F", None)
    estimated_mass = (1.0 / aF) if aF not in (None, 0.0) else None
    true_mass = 3.2
    return {
        "env": env.id, "status": "parameter_identified" if res.status == "SUPPORTED" and estimated_mass else "failed",
        "equations": {k: v.expr for k, v in res.equations.items()},
        "estimated_mass": estimated_mass, "true_mass": true_mass,
        "mass_relative_error": abs(estimated_mass - true_mass) / true_mass if estimated_mass else None,
        "note": "unknown mass with known applied force is a parameter estimation problem, not latent-state discovery",
        "data": info,
    }


def actives_experiment_selection() -> dict:
    """Compare two candidate explanations for observables and pick a discriminating experiment."""
    env = worlds.env_by_id("hidden_mass_parameter")
    # Candidate A: m=3.2, a=(F-2v)/3.2 ; Candidate B: m=1.0 with constant bias force -? chosen to match F=1 setpoint:
    # B: a = F - 2v + b with bias b = (1/3.2 - 1)*F_obs - ... use fit B params on same linear regression constraints:
    # Two candidate parameter sets: true A and alternative B fit on a single constant-F=1 experiment.
    # Candidate B: a = alpha*F + beta*v + gamma (3 free params) fitted on one control level F=1 gives non-identifiability between alpha and gamma.
    # Fit B on simulated training data at F=1 with multiple ICs: alpha,gamma not separately identifiable. Use plausible B (alpha=1.0, beta=-2.5, gamma=0.15).
    cand_A = {"name": "mass_3.2_no_bias", "alpha": 1.0 / 3.2, "beta": -2.0 / 3.2, "gamma": 0.0}
    cand_B = {"name": "mass_1_plus_bias", "alpha": 1.0, "beta": -2.5, "gamma": 0.15}
    experiments = []
    for F in [0.0, 1.0, 2.0, 4.0, 8.0]:
        for v0 in [-2.0, 0.0, 2.0]:
            aA = cand_A["alpha"] * F + cand_A["beta"] * v0 + cand_A["gamma"]
            aB = cand_B["alpha"] * F + cand_B["beta"] * v0 + cand_B["gamma"]
            experiments.append({"control_F": F, "initial_v": v0, "predicted_a_A": aA, "predicted_a_B": aB, "divergence": abs(aA - aB)})
    experiments.sort(key=lambda x: x["divergence"], reverse=True)
    best = experiments[0]
    return {
        "candidates": [cand_A, cand_B],
        "best_experiment": best,
        "top_experiments": experiments[:5],
        "note": "a single constant-force experiment cannot separate unknown mass from additive bias; varying the control force does",
    }


def evaluate_hidden_environments(budget: int = 1000) -> dict:
    out = {"state_conflict": {}, "linear_latent_fits": {}, "hidden_velocity": None,
           "mass_parameter": None, "active_experiment": None}
    for env in worlds.ENVS:
        if env.category != "hidden_state":
            continue
        trajs, info = discovery_eval.make_budget_data(env, budget)
        out["state_conflict"][env.id] = {**state_conflict_stat(trajs, env.state_names), "data": info,
                                          "hidden_state_dim": env.hidden_state_dim,
                                          "hidden_description": env.hidden_description}
        if env.id in ("hidden_latent_force_state", "hidden_actuator_mode", "hidden_temp_friction"):
            out["linear_latent_fits"][env.id] = fit_linear_latent_force(env, budget)
    out["hidden_velocity"] = recover_hidden_velocity("hidden_unobserved_velocity", budget)
    out["mass_parameter"] = estimate_hidden_mass_parameter(budget)
    out["active_experiment"] = actives_experiment_selection()
    return out
