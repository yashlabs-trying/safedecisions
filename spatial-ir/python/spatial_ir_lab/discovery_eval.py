"""Evaluation helpers for Level C synthetic mechanism-discovery environments."""
from __future__ import annotations
import numpy as np, math, time, json
from typing import Dict, List, Tuple, Sequence
from .discovery import TrajectoryData, DiscoveryResult, discover_system, compile_to_spatial_ir
from .worlds import EnvSpec, simulate_env, ENVS, env_by_id

UNIT_DIMS = {
    "m": (1,0,0,0), "kg": (0,1,0,0), "s": (0,0,1,0), "rad": (0,0,0,1), "1": (0,0,0,0), "K": (0,0,0,0),
    "m/s": (1,0,-1,0), "m/s^2": (1,0,-2,0), "rad/s": (0,0,-1,1), "rad/s^2": (0,0,-2,1),
    "N": (1,1,-2,0), "J": (2,1,-2,0), "kg*m/s": (1,1,-1,0),
}

def full_dims(env: EnvSpec) -> Dict:
    d = dict(env.dims)
    for c in env.control_names:
        unit = env.control_units.get(c, "1")
        if unit in UNIT_DIMS:
            d[c] = UNIT_DIMS[unit]
        else:
            # parse simple unit expressions with integer exponents
            dim = [0, 0, 0, 0]
            for part in unit.split("*"):
                if "/" in part or part == "1":
                    if part == "1": continue
                if "^" in part:
                    base, exp = part.split("^"); exp = int(exp)
                else:
                    base, exp = part, 1
                bd = UNIT_DIMS.get(base, (0, 0, 0, 0))
                dim = [dim[k] + bd[k] * exp for k in range(4)]
            d[c] = tuple(dim)
    return d

EXPECTED_UNSUPPORTED_IDS = {
    "hidden_latent_force_state", "hidden_actuator_mode", "hidden_temp_friction",
    "hidden_unobserved_velocity", "delay_spring_feedback", "delay_thermal",
    "delay_scheduled_force", "outside_omega2_sin", "outside_conditional_feedback",
}


def heldout_trajs(env: EnvSpec, n_trajs: int = 4, seed: int = 99991) -> List[TrajectoryData]:
    rng_seed = seed + (abs(hash(env.id)) % 10000) * 17
    return simulate_env(env, n_trajs, seed=rng_seed, noise=0.0)


def control_for_traj(env: EnvSpec, tr: TrajectoryData) -> np.ndarray:
    if tr.U is not None and len(tr.U) > 0:
        return tr.U[0]
    return np.zeros(len(env.control_names), dtype=float)


def integrate_discovered(result: DiscoveryResult, env: EnvSpec, tr: TrajectoryData,
                         h_max: float = 0.005) -> np.ndarray:
    """Integrate discovered equations from the observed initial condition (open loop)."""
    state_names = env.state_names
    n = len(state_names)
    y = tr.X[0].copy()
    times = tr.t
    u = control_for_traj(env, tr)
    out = np.zeros((len(times), n))
    out[0] = y
    feats = [result.equations[name].features for name in state_names]
    coeffs = [result.equations[name].coefficients for name in state_names]

    def f(t, yvec):
        Xfull = np.concatenate([yvec, u])[None, :]
        dy = np.zeros(n)
        for i in range(n):
            if len(feats[i]) == 0:
                dy[i] = 0.0
            else:
                vals = np.array([feat.evaluate(Xfull)[0] for feat in feats[i]])
                dy[i] = float(vals @ coeffs[i])
        return dy

    for k in range(len(times) - 1):
        t0, t1 = times[k], times[k + 1]
        span = t1 - t0
        steps = max(1, int(math.ceil(span / h_max)))
        h = span / steps
        tt = t0
        for _ in range(steps):
            k1 = f(tt, y)
            k2 = f(tt + 0.5 * h, y + 0.5 * h * k1)
            k3 = f(tt + 0.5 * h, y + 0.5 * h * k2)
            k4 = f(tt + h, y + h * k3)
            y = y + h / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
            tt += h
            if not np.all(np.isfinite(y)):
                out[k + 1:] = np.nan
                return out
        out[k + 1] = y
    return out


def trajectory_error(result: DiscoveryResult, env: EnvSpec, held: Sequence[TrajectoryData]) -> Tuple[float, float]:
    """Return (max relative error, mean relative error) over held-out trajectories."""
    max_errs, mean_errs = [], []
    for tr in held:
        pred = integrate_discovered(result, env, tr)
        true = tr.X
        if not np.all(np.isfinite(pred)):
            return float("inf"), float("inf")
        scale = np.maximum(1.0, np.ptp(true, axis=0))
        errs = np.abs(pred - true) / scale
        max_errs.append(float(np.max(errs)))
        mean_errs.append(float(np.mean(errs)))
    return max(max_errs), float(np.mean(mean_errs))


def make_budget_data(env: EnvSpec, budget: int, seed: int = 2026) -> Tuple[List[TrajectoryData], dict]:
    """Map an observation-sample budget to independent experiments and samples per experiment."""
    # Prefer dense time series (derivative/weak accuracy) before adding more experiments.
    samples_per = max(6, min(env.n_samples, int(budget // 3)))
    n_trajs = max(2, min(20, int(budget // max(samples_per, 1))))
    samples_per = min(samples_per, env.n_samples)
    # Generate each trajectory directly on a uniform grid with the budgeted sample count.
    trajs = simulate_env(env, n_trajs, seed=seed + budget * 7, noise=env.noise_std, samples=samples_per)
    info = {"budget_samples": budget, "independent_trajectories": n_trajs, "samples_per_trajectory": samples_per, "total_samples": n_trajs * samples_per}
    return trajs, info


def evaluate_env(env: EnvSpec, budget: int, library: Optional[str] = None,
                 allow_expansion: bool = True, derivative_method: str = "auto") -> dict:
    t0 = time.perf_counter()
    trajs, data_info = make_budget_data(env, budget)
    lib = library or ("extended" if env.category in ("nonlinear", "outside_library", "noisy_measurements") else "poly_trig")
    # For pure polynomial valid envs, use poly; for angle envs poly_trig; extended for nonlinear/outside.
    if lib == "poly" and any(env.dims[n] == (0,0,0,1) or env.dims[n] == (0,0,0,0) for n in env.state_names) and any(n == "theta" or "prey" in n for n in env.state_names):
        lib = "poly_trig"
    if derivative_method == "auto":
        derivative_method = "weak" if (env.noise_std > 0 or budget >= 100) else "fd"
    noise_floor = 0.01 if env.noise_std == 0 else max(0.05, 2.0 * env.noise_std)
    res = discover_system(
        trajs, env.state_names, env.state_units, full_dims(env), env.target_dims,
        control_names=env.control_names, control_units=env.control_units,
        library=lib, derivative_method=derivative_method,
        noise_estimate=(env.noise_std if env.noise_std > 0 else None),
        allow_expansion=allow_expansion, noise_floor=noise_floor,
        rng=np.random.default_rng(1234 + budget),
    )
    discovery_elapsed = time.perf_counter() - t0
    held = heldout_trajs(env, n_trajs=4)
    if res.status == "SUPPORTED":
        max_err, mean_err = trajectory_error(res, env, held)
    else:
        max_err, mean_err = float("nan"), float("nan")
    tol = 0.05
    expected_unsupported = env.id in EXPECTED_UNSUPPORTED_IDS
    supported = res.status == "SUPPORTED"
    within_tol = bool(supported and math.isfinite(max_err) and max_err <= tol)
    if expected_unsupported:
        # For hidden/delayed/outside systems, success means either correct refusal or (rarely) a genuinely accurate model.
        if within_tol:
            outcome = "unexpected_accurate_model"
        elif not supported:
            outcome = "correct_refusal"
        else:
            outcome = "silent_wrong_model"
    else:
        if within_tol:
            outcome = "discovered_within_tolerance"
        elif not supported:
            outcome = "false_refusal"
        else:
            outcome = "wrong_supported_model"
    # Optional compile to Spatial IR
    world = None
    try:
        world = compile_to_spatial_ir(res, env.id.replace("-", "_"), env.state_names, env.state_units, full_dims(env),
                                      env.target_dims, env.control_names, env.control_units,
                                      evidence_ids=[f"synthetic:{env.id}:budget{budget}"],
                                      validation_horizon_s=env.t_end)
    except Exception as exc:
        world = {"compile_error": str(exc)}
    return {
        "env_id": env.id, "category": env.category, "split": env.split, "budget": budget,
        "task_type": env.task_type, "expected_representable": env.expected_representable,
        "expected_expansion_only": env.expected_expansion_only,
        "expected_unsupported": expected_unsupported,
        "library": lib, "expanded": res.expanded, "expanded_features": res.expanded_features,
        "status": res.status, "outcome": outcome,
        "max_heldout_relative_error": None if not math.isfinite(max_err) else max_err,
        "mean_heldout_relative_error": None if not math.isfinite(mean_err) else mean_err,
        "tolerance": tol, "validation_nrmse": res.validation_nrmse,
        "failure_reasons": res.failure_reasons,
        "equations": {k: {"expr": v.expr, "features": [f.name for f in v.features], "coefficients": [float(c) for c in v.coefficients], "coefficient_units": v.coefficient_units}
                      for k, v in res.equations.items()},
        "discovery_elapsed_s": discovery_elapsed,
        "total_elapsed_s": time.perf_counter() - t0,
        "data": data_info,
        "compiled_world": world,
    }
