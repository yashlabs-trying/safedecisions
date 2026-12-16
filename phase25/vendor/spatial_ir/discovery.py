"""Offline equation discovery pipeline for Spatial IR.

Pipeline:
  observations -> state representation -> candidate mathematical features
  -> parameter fitting -> sparse equation discovery -> competing hypotheses
  -> independent counterexample / validation trajectories -> executable mechanism
  -> Spatial IR JSON.

This module is an experimental offline tool. It never calls an LLM.
Every supplied prior (feature library) is documented in FEATURE_LIBRARY_PRIORS
and can be disabled by selecting a smaller library.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple
import math, time, json, itertools
import numpy as np
from scipy.signal import savgol_filter

# Dimension tuple: (L, M, T, Angle)
DIM = Tuple[int, int, int, int]
D_ZERO: DIM = (0, 0, 0, 0)
D_L: DIM = (1, 0, 0, 0)
D_M: DIM = (0, 1, 0, 0)
D_T: DIM = (0, 0, 1, 0)
D_A: DIM = (0, 0, 0, 1)
D_V: DIM = (1, 0, -1, 0)
D_ACC: DIM = (1, 0, -2, 0)
D_ANGVEL: DIM = (0, 0, -1, 1)

def dim_add(a: DIM, b: DIM) -> DIM:
    return tuple(x + y for x, y in zip(a, b))  # type: ignore

def dim_sub(a: DIM, b: DIM) -> DIM:
    return tuple(x - y for x, y in zip(a, b))  # type: ignore

def dim_mul(a: DIM, k: int) -> DIM:
    return tuple(x * k for x in a)  # type: ignore

def dim_unit_str(d: DIM) -> str:
    parts = []
    for base, e in zip(["m", "kg", "s", "rad"], d):
        if e != 0:
            parts.append(f"{base}^{e}")
    return "*".join(parts) if parts else "1"

def dim_is_angle_like(d: DIM) -> bool:
    return d == D_A or d == D_ZERO

FEATURE_LIBRARY_PRIORS = {
    "poly": "constant, linear state/control terms, and all quadratic monomials x_i*x_j (including x_i^2).",
    "poly_trig": "poly plus sin(x_i) and cos(x_i) only for angle-dimensioned or dimensionless variables.",
    "extended": "poly_trig plus x_i*|x_i| (quadratic drag), 1/(1+x_i^2) for angle/dimensionless variables, and generic radial rational terms x_i/r^k, 1/r^k (k=1,2,3) for the group of length-dimensioned variables (r = sqrt(sum x_j^2)).",
    "expanded": "extended plus bounded generic compositions selected by residual correlation from a composition pool (x_i*sin(x_j), sin(x_i)*cos(x_j), x_i*|x_j|, x_i*exp(-x_j^2), x_i/(1+x_j^2), sin(x_i)/(1+x_j^2), products of base features).",
}


@dataclass
class Feature:
    name: str
    expr: str
    fn: Callable[[np.ndarray], np.ndarray]
    dim: DIM
    origin: str = "base"

    def evaluate(self, X: np.ndarray) -> np.ndarray:
        return np.asarray(self.fn(X), dtype=float).reshape(-1)


@dataclass
class TrajectoryData:
    t: np.ndarray
    X: np.ndarray            # observed state (T, d_state)
    U: Optional[np.ndarray] = None  # controls (T, k)
    meta: Dict = field(default_factory=dict)


def all_arrays(trajs: Sequence[TrajectoryData], include_controls: bool = True) -> np.ndarray:
    rows = []
    for tr in trajs:
        if include_controls and tr.U is not None:
            rows.append(np.hstack([tr.X, tr.U]))
        else:
            rows.append(tr.X)
    return np.vstack(rows)


def build_library(variables: Sequence[str], dims: Dict[str, DIM], library: str = "poly") -> List[Feature]:
    """Build a documented generic feature library (no target-specific features)."""
    names = list(variables)
    d = len(names)
    feats: List[Feature] = []

    def add(name: str, expr: str, fn: Callable[[np.ndarray], np.ndarray], dim: DIM, origin: str = "base"):
        feats.append(Feature(name=name, expr=expr, fn=fn, dim=dim, origin=origin))

    add("1", "1", lambda X: np.ones(X.shape[0]), D_ZERO)
    for i, n in enumerate(names):
        add(n, n, lambda X, i=i: X[:, i], dims[n])
    if library in ("poly", "poly_trig", "extended", "expanded"):
        for i in range(d):
            for j in range(i, d):
                ni, nj = names[i], names[j]
                add(f"{ni}*{nj}", f"{ni}*{nj}" if i != j else f"{ni}^2", lambda X, i=i, j=j: X[:, i] * X[:, j], dim_add(dims[ni], dims[nj]))
    if library in ("poly_trig", "extended", "expanded"):
        for i, n in enumerate(names):
            if dim_is_angle_like(dims[n]):
                add(f"sin({n})", f"sin({n})", lambda X, i=i: np.sin(X[:, i]), D_ZERO)
                add(f"cos({n})", f"cos({n})", lambda X, i=i: np.cos(X[:, i]), D_ZERO)
    if library in ("extended", "expanded"):
        for i, n in enumerate(names):
            add(f"abs({n})*{n}", f"abs({n})*{n}", lambda X, i=i: np.abs(X[:, i]) * X[:, i], dim_mul(dims[n], 2), origin="extended")
            if dim_is_angle_like(dims[n]):
                add(f"1/(1+{n}^2)", f"1/(1+{n}^2)", lambda X, i=i: 1.0 / (1.0 + X[:, i] ** 2), D_ZERO, origin="extended")
        # Generic radial rational basis over the group of length-dimensioned variables.
        length_idx = [i for i, n in enumerate(names) if dims[n] == D_L]
        if len(length_idx) >= 2:
            def r2(X, idx=length_idx):
                return sum(X[:, i] ** 2 for i in idx)
            def r(X, idx=length_idx):
                return np.sqrt(np.maximum(r2(X, idx), 1e-18))
            for k in (1, 2, 3):
                add(f"1/r^{k}", f"1/((sum of length coordinates squared)^({k}/2))", lambda X, k=k: 1.0 / np.maximum(r(X) ** k, 1e-12), dim_mul(D_L, -k), origin="radial")
                for i in length_idx:
                    n = names[i]
                    add(f"{n}/r^{k}", f"{n}/r^{k}", lambda X, i=i, k=k: X[:, i] / np.maximum(r(X) ** k, 1e-12), dim_sub(D_L, dim_mul(D_L, k)), origin="radial")
    return feats


def expanded_feature_pool(variables: Sequence[str], dims: Dict[str, DIM], base_library: str = "extended") -> List[Feature]:
    """Generic composition pool used for bounded hypothesis-space expansion."""
    base = build_library(variables, dims, base_library)
    pool: List[Feature] = []
    seen = set()
    def add(name: str, expr: str, fn, dim: DIM):
        if name in seen: return
        seen.add(name)
        pool.append(Feature(name=name, expr=expr, fn=fn, dim=dim, origin="expanded"))
    d = len(variables)
    for i, n in enumerate(variables):
        for j, m in enumerate(variables):
            if dim_is_angle_like(dims[m]):
                add(f"{n}*sin({m})", f"{n}*sin({m})", lambda X, i=i, j=j: X[:, i] * np.sin(X[:, j]), dim_add(dims[n], D_ZERO))
                add(f"{n}*cos({m})", f"{n}*cos({m})", lambda X, i=i, j=j: X[:, i] * np.cos(X[:, j]), dim_add(dims[n], D_ZERO))
                add(f"sin({n})*cos({m})", f"sin({n})*cos({m})", lambda X, i=i, j=j: np.sin(X[:, i]) * np.cos(X[:, j]), D_ZERO)
                add(f"sin({n})/(1+{m}^2)", f"sin({n})/(1+{m}^2)", lambda X, i=i, j=j: np.sin(X[:, i]) / (1.0 + X[:, j] ** 2), D_ZERO)
            if dim_is_angle_like(dims[n]):
                add(f"sin({n})*exp(-{m}^2)", f"sin({n})*exp(-{m}^2)", lambda X, i=i, j=j: np.sin(X[:, i]) * np.exp(-X[:, j] ** 2), D_ZERO)
                add(f"sin({n})/(1+{m}^2)", f"sin({n})/(1+{m}^2)", lambda X, i=i, j=j: np.sin(X[:, i]) / (1.0 + X[:, j] ** 2), D_ZERO)
        add(f"abs({n})*{n}", f"abs({n})*{n}", lambda X, i=i: X[:, i] * np.abs(X[:, i]), dim_mul(dims[n], 2))
        add(f"exp(-{n}^2)", f"exp(-{n}^2)", lambda X, i=i: np.exp(-X[:, i] ** 2), D_ZERO)
        add(f"{n}^3", f"{n}^3", lambda X, i=i: X[:, i] ** 3, dim_mul(dims[n], 3))
        add(f"{n}/(1+{n}^2)", f"{n}/(1+{n}^2)", lambda X, i=i: X[:, i] / (1.0 + X[:, i] ** 2), dims[n])
        for j, m in enumerate(variables):
            if i < j:
                add(f"{n}*exp(-{m}^2)", f"{n}*exp(-{m}^2)", lambda X, i=i, j=j: X[:, i] * np.exp(-X[:, j] ** 2), dim_add(dims[n], D_ZERO))
                add(f"{m}*exp(-{n}^2)", f"{m}*exp(-{n}^2)", lambda X, i=i, j=j: X[:, j] * np.exp(-X[:, i] ** 2), dim_add(dims[m], D_ZERO))
                add(f"sin({n})*sin({m})", f"sin({n})*sin({m})", lambda X, i=i, j=j: np.sin(X[:, i]) * np.sin(X[:, j]), D_ZERO)
                add(f"sin({n})*cos({m})", f"sin({n})*cos({m})", lambda X, i=i, j=j: np.sin(X[:, i]) * np.cos(X[:, j]), D_ZERO)
    # Products of base linear variables with base nonlinear features are already covered above.
    return pool


def estimate_derivatives_fd(trajs: Sequence[TrajectoryData], smooth: bool = True, window: int = 11, polyorder: int = 3) -> List[np.ndarray]:
    out = []
    for tr in trajs:
        X = tr.X.copy()
        T = X.shape[0]
        if smooth and T >= window and window % 2 == 1 and window > polyorder:
            Xs = savgol_filter(X, window_length=window, polyorder=polyorder, axis=0, mode="interp")
        else:
            Xs = X
        dX = np.gradient(Xs, tr.t, axis=0)
        out.append(dX)
    return out


def weak_form_system(trajs: Sequence[TrajectoryData], feats: List[Feature], target_idx: int,
                     window_s: float = 1.0, stride_s: float = 0.25) -> Tuple[np.ndarray, np.ndarray]:
    """Weak/integral formulation using compact test function phi(s)=(1-s^2)^3.

    LHS = -integral x_target * dphi/dt dt ; RHS = integral phi * theta(x,u) dt.
    Avoids numerical differentiation of noisy measurements.
    """
    rows_A, rows_b = [], []
    for tr in trajs:
        t = tr.t
        T = len(t)
        dt = float(np.median(np.diff(t)))
        L = max(8, int(round(window_s / dt)))
        stride = max(1, int(round(stride_s / dt)))
        if L >= T:
            L = T - 1
        if L < 4:
            continue
        Xfull = np.hstack([tr.X, tr.U]) if tr.U is not None else tr.X
        theta = np.column_stack([f.evaluate(Xfull) for f in feats])
        for start in range(0, T - L, stride):
            tt = t[start:start + L + 1]
            mid = 0.5 * (tt[0] + tt[-1])
            half = 0.5 * (tt[-1] - tt[0])
            s = (tt - mid) / half  # [-1, 1]
            phi = (1.0 - s ** 2) ** 3
            dphi_dt = (-6.0 * s * (1.0 - s ** 2) ** 2) / half
            x = tr.X[start:start + L + 1, target_idx]
            lhs = -np.trapezoid(x * dphi_dt, tt)
            w = phi
            # integrate each feature with trapezoid weights
            rhs = np.trapezoid(theta[start:start + L + 1] * w[:, None], tt, axis=0)
            rows_A.append(rhs)
            rows_b.append(lhs)
    if not rows_A:
        return np.zeros((0, len(feats))), np.zeros(0)
    return np.vstack(rows_A), np.asarray(rows_b)


def stlsq(Theta: np.ndarray, y: np.ndarray, threshold_frac: float = 0.05, alpha: float = 1e-8, max_iter: int = 12) -> Tuple[np.ndarray, List[int]]:
    """Sequentially thresholded least squares with column scaling and ridge regularization."""
    n, p = Theta.shape
    if n == 0:
        return np.zeros(p), []
    norms = np.linalg.norm(Theta, axis=0)
    norms[norms < 1e-12] = 1.0
    Ts = Theta / norms
    active = np.ones(p, dtype=bool)
    coef = np.zeros(p)
    for _ in range(max_iter):
        idx = np.where(active)[0]
        if len(idx) == 0:
            break
        A = Ts[:, idx]
        # ridge via augmented rows
        if alpha > 0:
            aug = np.vstack([A, math.sqrt(alpha * max(n, 1)) * np.eye(len(idx))])
            b = np.concatenate([y, np.zeros(len(idx))])
        else:
            aug, b = A, y
        c_sub, *_ = np.linalg.lstsq(aug, b, rcond=None)
        coef = np.zeros(p)
        coef[idx] = c_sub
        # threshold on coefficients in original feature coordinates
        orig = coef / norms
        # threshold relative to largest active coefficient magnitude
        max_abs = np.max(np.abs(orig[idx])) if len(idx) else 0.0
        thresh = threshold_frac * max_abs
        new_active = active.copy()
        new_active[idx] = np.abs(orig[idx]) >= thresh
        if np.array_equal(new_active, active):
            break
        active = new_active
    idx = np.where(active)[0]
    out = np.zeros(p)
    if len(idx):
        c_sub, *_ = np.linalg.lstsq(Ts[:, idx], y, rcond=None)
        out[idx] = c_sub / norms[idx]
    return out, list(idx)


@dataclass
class DiscoveredEquation:
    target: str
    features: List[Feature]
    coefficients: np.ndarray
    selected_indices: List[int]
    expr: str
    coefficient_units: List[str]
    diagnostics: Dict

@dataclass
class DiscoveryResult:
    status: str  # "SUPPORTED" | "UNKNOWN"
    equations: Dict[str, DiscoveredEquation]
    library_used: str
    expanded: bool
    expanded_features: List[str]
    validation_nrmse: Dict[str, float]
    failure_reasons: List[str]
    diagnostics: Dict
    elapsed_s: float


def _eval_feats(feats: List[Feature], Xfull: np.ndarray) -> np.ndarray:
    if not feats:
        return np.zeros((Xfull.shape[0], 0))
    return np.column_stack([f.evaluate(Xfull) for f in feats])


def fit_single_target(train_trajs: Sequence[TrajectoryData], val_trajs: Sequence[TrajectoryData],
                      feats: List[Feature], target_name: str, target_idx: int,
                      derivative_method: str = "fd", smooth: bool = True,
                      thresholds: Sequence[float] = (0.01, 0.03, 0.06, 0.12, 0.2),
                      feature_scale: float = 1.0) -> Tuple[DiscoveredEquation, Dict]:
    d_train = estimate_derivatives_fd(train_trajs, smooth=smooth, window=11)
    d_val = estimate_derivatives_fd(val_trajs, smooth=smooth, window=11)
    if derivative_method == "weak":
        A_list, b_list = [], []
        # weak form per trajectory then split by trajectory is handled by building per target using all training points windows
        A_train, y_train = weak_form_system(train_trajs, feats, target_idx)
        A_val, y_val = weak_form_system(val_trajs, feats, target_idx)
    else:
        X_train = np.vstack([np.hstack([t.X, t.U]) if t.U is not None else t.X for t in train_trajs])
        X_val = np.vstack([np.hstack([t.X, t.U]) if t.U is not None else t.X for t in val_trajs])
        A_train = _eval_feats(feats, X_train)
        y_train = np.concatenate([d[:, target_idx] for d in d_train])
        A_val = _eval_feats(feats, X_val)
        y_val = np.concatenate([d[:, target_idx] for d in d_val])
    if A_train.shape[0] == 0:
        raise ValueError("empty training system")
    y_scale = max(float(np.sqrt(np.mean(y_train ** 2))), float(np.std(y_train)), 1e-12)
    # Column standardization by magnitudes over training data.
    col_scale = np.maximum(np.sqrt(np.mean(A_train ** 2, axis=0)), 1e-12)
    Atr = A_train / col_scale
    Ava = A_val / col_scale
    # Candidate fits with backward pruning (drops collinear spurious terms while
    # retaining small genuinely predictive terms such as weak damping).
    penalty_per_term = 0.02
    y_val_std = max(float(np.sqrt(np.mean(y_val ** 2))), float(np.std(y_val)), 1e-12)
    def eval_support(support: List[int]) -> Tuple[float, np.ndarray]:
        if not support:
            return float(np.sqrt(np.mean(y_val ** 2)) / y_val_std), np.zeros(0)
        A_s = Atr[:, support]
        c_s, *_ = np.linalg.lstsq(A_s, y_train, rcond=None)
        pred = Ava[:, support] @ c_s
        return float(np.sqrt(np.mean((pred - y_val) ** 2)) / y_val_std), c_s
    def prune(support: List[int]) -> Tuple[List[int], float]:
        cur = sorted(set(support))
        nr, _ = eval_support(cur)
        best_score = nr + penalty_per_term * len(cur)
        while len(cur) > 0:
            best_drop = None
            for j in cur:
                sub = [i for i in cur if i != j]
                nr_sub, _ = eval_support(sub)
                sc = nr_sub + penalty_per_term * len(sub)
                if best_drop is None or sc < best_drop[0]:
                    best_drop = (sc, sub, nr_sub)
            if best_drop is not None and best_drop[0] < best_score - 1e-9:
                best_score = best_drop[0]; cur = best_drop[1]
            else:
                break
        nr, _ = eval_support(cur)
        return cur, nr
    best = None
    diagnostics = {"threshold_search": [], "n_train": int(A_train.shape[0]), "rank": int(np.linalg.matrix_rank(Atr)), "condition": float(np.linalg.cond(Atr)) if Atr.size else 0.0}
    for tf in thresholds:
        # STLSQ on standardized columns, then unscale.
        coef_s, idx = stlsq(Atr, y_train, threshold_frac=tf)
        pruned_idx, nrmse = prune(list(idx))
        coef_s, _ = stlsq(Atr[:, pruned_idx], y_train, threshold_frac=0.0) if pruned_idx else (np.zeros(0), [])
        coef = np.zeros(len(feats))
        if pruned_idx:
            coef[pruned_idx] = coef_s / col_scale[pruned_idx]
        fit_train = float(np.sqrt(np.mean((A_train @ coef - y_train) ** 2)) / y_scale) if A_train.shape[1] else 0.0
        complexity = len(pruned_idx)
        # stability: compare support across leave-one-trajectory-out if >=2 train trajs
        stability = 1.0
        if len(train_trajs) >= 2:
            supports = []
            max_holdout_checks = min(len(train_trajs), 4)
            for k in range(max_holdout_checks):
                sub = [t for j, t in enumerate(train_trajs) if j != k]
                Xs = np.vstack([np.hstack([t.X, t.U]) if t.U is not None else t.X for t in sub])
                ds = estimate_derivatives_fd(sub, smooth=smooth, window=11)
                As = _eval_feats(feats, Xs) / col_scale
                ys = np.concatenate([d[:, target_idx] for d in ds])
                cs, idx_s = stlsq(As, ys, threshold_frac=tf)
                supports.append(set(idx_s))
            if supports:
                inter = set.intersection(*supports)
                union = set.union(*supports)
                stability = len(inter) / max(len(union), 1)
        # score favors validation accuracy, small complexity, and stability.
        score = nrmse + penalty_per_term * complexity + 0.03 * (1.0 - stability)
        diagnostics["threshold_search"].append({"threshold_frac": tf, "n_terms": complexity, "pruned_terms": [feats[i].name for i in pruned_idx], "val_nrmse": nrmse, "train_nrmse": fit_train, "stability": stability, "score": score})
        if best is None or score < best[0]:
            best = (score, tf, coef, pruned_idx, nrmse, stability)
    assert best is not None
    _, tf, coef, idx, nrmse, stability = best
    # Build expression from selected terms.
    selected = [feats[i] for i in idx if abs(coef[i]) > 0]
    # Re-fit on selected features with tiny ridge for numerical stability.
    if selected:
        sel_idx = [i for i in idx if abs(coef[i]) > 0]
        A_sel = A_train[:, sel_idx]
        c_sel, *_ = np.linalg.lstsq(A_sel, y_train, rcond=None)
        pred_val = A_val[:, sel_idx] @ c_sel
        nrmse = float(np.sqrt(np.mean((pred_val - y_val) ** 2)) / y_val_std)
        coef = np.zeros(len(feats))
        for j, i in enumerate(sel_idx):
            coef[i] = float(c_sel[j])
        selected = [feats[i] for i in sel_idx]
        coeffs = np.array([coef[i] for i in sel_idx])
    else:
        coeffs = np.array([])
    # Tiny terms are zeroed.
    keep = [k for k in range(len(selected)) if abs(coeffs[k]) > 1e-12]
    selected = [selected[k] for k in keep]
    coeffs = coeffs[keep]
    terms = []
    cunits = []
    target_deriv_dim = None
    # Compute coefficient units from target derivative dimension supplied later via diagnostics.
    for c, f in zip(coeffs, selected):
        c_name = f"p_{target_name}_{len(terms)}"
        if f.expr == "1":
            terms.append(f"{c:.12g}")
        elif f.name == f.expr and "*" not in f.name and "/" not in f.name and "(" not in f.name and "^" not in f.name:
            terms.append(f"{c:.12g}*{f.expr}")
        else:
            terms.append(f"{c:.12g}*({f.expr})")
        cunits.append(dim_unit_str(dim_sub(target_deriv_dim or D_ZERO, f.dim)))
    expr = " + ".join(terms) if terms else "0"
    # Replace signed formatting for negative coefficients to be explicit.
    expr = expr.replace("+ -", "- ")
    equation = DiscoveredEquation(target=target_name, features=selected, coefficients=coeffs, selected_indices=idx, expr=expr, coefficient_units=cunits, diagnostics=diagnostics)
    diagnostics["selected_val_nrmse"] = nrmse
    diagnostics["stability"] = stability
    diagnostics["threshold_frac"] = tf
    return equation, diagnostics


def discover_system(trajs: Sequence[TrajectoryData], state_names: Sequence[str], state_units: Dict[str, str],
                    dims: Dict[str, DIM], target_dims: Dict[str, DIM],
                    control_names: Sequence[str] = (), control_units: Optional[Dict[str, str]] = None,
                    library: str = "poly", derivative_method: str = "fd",
                    noise_estimate: Optional[float] = None, smooth: Optional[bool] = None,
                    allow_expansion: bool = True, max_expansion_rounds: int = 2,
                    noise_floor: float = 0.08, min_trajectories: int = 2,
                    rng: Optional[np.random.Generator] = None) -> DiscoveryResult:
    t_start = time.perf_counter()
    rng = rng or np.random.default_rng(0)
    if smooth is None:
        smooth = bool(noise_estimate is not None and noise_estimate > 0.0)
    control_names = list(control_names)
    variables = list(state_names) + control_names
    dims_all = dict(dims)
    if control_units is not None:
        for c in control_names:
            # controls should have their dimension in dims dict; caller supplies via dims
            pass
    # Train/validation split by trajectory (never random points within a trajectory).
    idx = np.arange(len(trajs))
    if len(trajs) >= min_trajectories:
        rng.shuffle(idx)
        n_val = max(1, len(trajs) // 4)
        val_idx = set(idx[:n_val].tolist())
        train = [trajs[i] for i in range(len(trajs)) if i not in val_idx]
        val = [trajs[i] for i in range(len(trajs)) if i in val_idx]
    else:
        train, val = list(trajs), list(trajs)
    failure_reasons: List[str] = []
    expanded = False
    expanded_names: List[str] = []
    all_feats = build_library(variables, dims_all, library)
    equations: Dict[str, DiscoveredEquation] = {}
    val_scores: Dict[str, float] = {}
    diagnostics_all: Dict = {"library": library, "initial_features": [f.name for f in all_feats], "derivative_method": derivative_method, "n_train_trajs": len(train), "n_val_trajs": len(val)}
    for ti, name in enumerate(state_names):
        eq, diag = fit_single_target(train, val, all_feats, name, ti, derivative_method=derivative_method, smooth=smooth)
        # Attach dimensionally correct coefficient units using target derivative dimensions.
        ti_dim = target_dims.get(name)
        if ti_dim is not None:
            eq.coefficient_units = [dim_unit_str(dim_sub(ti_dim, f.dim)) for f in eq.features]
        equations[name] = eq
        val_scores[name] = float(diag.get("selected_val_nrmse", 1.0))
        diagnostics_all[name] = diag
    # Hypothesis-space expansion if residuals are high.
    if allow_expansion and any(v > noise_floor for v in val_scores.values()) and library in ("poly", "poly_trig", "extended"):
        pool = expanded_feature_pool(variables, dims_all, library if library != "poly" else "poly_trig")
        pool = [f for f in pool if f.name not in {g.name for g in all_feats}]
        for round_no in range(max_expansion_rounds):
            improved_any = False
            # Choose target with worst validation score.
            worst_name = max(val_scores, key=lambda k: val_scores[k])
            if val_scores[worst_name] <= noise_floor:
                break
            ti = list(state_names).index(worst_name)
            def system_matrix(trajs_in, feature_list):
                if derivative_method == "weak":
                    return weak_form_system(trajs_in, feature_list, ti)
                X_all = np.vstack([np.hstack([t.X, t.U]) if t.U is not None else t.X for t in trajs_in])
                d_all = estimate_derivatives_fd(trajs_in, smooth=smooth, window=11)
                return _eval_feats(feature_list, X_all), np.concatenate([d[:, ti] for d in d_all])
            # Select candidates by their actual validation error reduction when added to the
            # current model (bounded candidate evaluation).
            A_tr_sys, y_tr_sys = system_matrix(train, all_feats)
            A_val_sys, y_val_sys = system_matrix(val, all_feats)
            val_scale = max(float(np.sqrt(np.mean(y_val_sys ** 2))), 1e-12)
            base_coef_val, *_ = np.linalg.lstsq(A_tr_sys, y_tr_sys, rcond=None)
            base_val_rmse = float(np.sqrt(np.mean((A_val_sys @ base_coef_val - y_val_sys) ** 2)))
            def feature_column(trajs_in, feat):
                if derivative_method == "weak":
                    Af, _ = weak_form_system(trajs_in, [feat], ti)
                    return Af[:, 0] if Af.shape[1] else np.zeros(0)
                X_in = np.vstack([np.hstack([t.X, t.U]) if t.U is not None else t.X for t in trajs_in])
                return feat.evaluate(X_in)
            scored = []
            for f in pool:
                c_tr = feature_column(train, f)
                c_val = feature_column(val, f)
                if len(c_tr) != len(y_tr_sys) or len(c_val) != len(y_val_sys):
                    continue
                if not np.all(np.isfinite(c_tr)) or not np.all(np.isfinite(c_val)):
                    continue
                if np.std(c_tr) < 1e-12 or np.std(c_val) < 1e-12:
                    continue
                A2_tr = np.column_stack([A_tr_sys, c_tr])
                A2_val = np.column_stack([A_val_sys, c_val])
                coef2, *_ = np.linalg.lstsq(A2_tr, y_tr_sys, rcond=None)
                rmse2 = float(np.sqrt(np.mean((A2_val @ coef2 - y_val_sys) ** 2)))
                improvement = (base_val_rmse - rmse2) / val_scale
                scored.append((improvement, f))
            scored.sort(key=lambda x: x[0], reverse=True)
            added = [f for imp, f in scored[:6] if imp > 1e-6]
            if not added:
                break
            candidate_feats = all_feats + added
            eq2, diag2 = fit_single_target(train, val, candidate_feats, worst_name, ti, derivative_method=derivative_method, smooth=smooth)
            if diag2.get("selected_val_nrmse", 1.0) < val_scores[worst_name] - 0.01:
                all_feats = candidate_feats
                equations[worst_name] = eq2
                ti_dim = target_dims.get(worst_name)
                if ti_dim is not None:
                    eq2.coefficient_units = [dim_unit_str(dim_sub(ti_dim, f.dim)) for f in eq2.features]
                val_scores[worst_name] = float(diag2["selected_val_nrmse"])
                expanded = True
                improved_any = True
                expanded_names.extend(f.name for f in added if any(ff.name == f.name for ff in eq2.features) or True)
                pool = [f for f in pool if f.name not in {g.name for g in added}]
                diagnostics_all[f"expansion_round_{round_no}"] = {"target": worst_name, "added_candidates": [f.name for f in added], "new_val_nrmse": val_scores[worst_name]}
            else:
                pool = [f for f in pool if f.name not in {g.name for g in added}]
            if not improved_any:
                break
    # Refusal / failure diagnosis.
    status = "SUPPORTED"
    for name, score in val_scores.items():
        if score > noise_floor:
            status = "UNKNOWN"
    if len(trajs) < 1:
        status = "UNKNOWN"; failure_reasons.append("insufficient_data")
    # Identifiability: check rank / repeated-state conflicting derivative observations.
    for ti, name in enumerate(state_names):
        X_train = np.vstack([np.hstack([t.X, t.U]) if t.U is not None else t.X for t in train])
        d_train = estimate_derivatives_fd(train, smooth=smooth, window=11)
        y = np.concatenate([d[:, ti] for d in d_train])
        # Duplicate/near-duplicate observed states with very different derivatives indicate hidden state.
        if len(X_train) > 20:
            # bucket by rounded normalized state (only when no controls)
            if not control_names:
                keys = np.round(X_train, 3)
                buckets: Dict[tuple, List[float]] = {}
                for row, yv in zip(keys, y):
                    buckets.setdefault(tuple(row.tolist()), []).append(float(yv))
                conflicts = [np.std(vs) for vs in buckets.values() if len(vs) >= 2]
                if conflicts and float(np.max(conflicts)) > 0.2 * max(float(np.std(y)), 1e-9):
                    failure_reasons.append("hidden_variables_or_conflicting_unobserved_state")
        if val_scores.get(name, 0.0) > noise_floor:
            eq = equations[name]
            if eq.selected_indices is not None and len(eq.selected_indices) == 0:
                failure_reasons.append(f"{name}:optimization_or_feature_failure")
            elif noise_estimate is not None and noise_estimate > 0.05 and val_scores[name] < 2.5 * noise_estimate:
                failure_reasons.append(f"{name}:measurement_noise_limited")
            elif allow_expansion and expanded:
                failure_reasons.append(f"{name}:inadequate_features_outside_expanded_library")
            else:
                failure_reasons.append(f"{name}:inadequate_features_or_state_representation")
    failure_reasons = sorted(set(failure_reasons))
    if status == "UNKNOWN" and not failure_reasons:
        failure_reasons.append("validation_residual_above_threshold")
    elapsed = time.perf_counter() - t_start
    return DiscoveryResult(status=status, equations=equations, library_used=library, expanded=expanded,
                           expanded_features=sorted(set(expanded_names)), validation_nrmse=val_scores,
                           failure_reasons=failure_reasons, diagnostics=diagnostics_all, elapsed_s=elapsed)


def compile_to_spatial_ir(result: DiscoveryResult, world_name: str, state_names: Sequence[str],
                          state_units: Dict[str, str], dims: Dict[str, DIM], target_dims: Dict[str, DIM],
                          control_names: Sequence[str] = (), control_units: Optional[Dict[str, str]] = None,
                          evidence_ids: Optional[Sequence[str]] = None,
                          validation_horizon_s: Optional[float] = None,
                          initial_scalars: Optional[Dict[str, float]] = None) -> dict:
    """Compile discovered equations into a Spatial IR ODE mechanism world JSON."""
    control_names = list(control_names or [])
    control_units = control_units or {}
    parameters = []
    derivative_strings = {}
    for name in state_names:
        eq = result.equations[name]
        terms = []
        ti_dim = target_dims[name]
        for k, (c, f) in enumerate(zip(eq.coefficients, eq.features)):
            p_name = f"p_{name}_{k}"
            unit = dim_unit_str(dim_sub(ti_dim, f.dim))
            parameters.append({
                "name": p_name, "value": float(c), "unit": unit,
                "provenance": "learned", "description": f"learned coefficient for feature `{f.name}` in d({name})/dt",
            })
            if f.expr == "1":
                terms.append(p_name)
            elif f.name == f.expr and all(ch.isalnum() or ch == "_" for ch in f.name):
                terms.append(f"{p_name}*{f.expr}")
            else:
                terms.append(f"{p_name}*({f.expr})")
        derivative_strings[name] = " + ".join(terms) if terms else "0"
    variables = list(state_names) + control_names
    dims_all = dict(dims)
    world = {
        "ir_version": "0.1.0",
        "name": world_name,
        "description": f"Spatial IR world compiled from discovered equations (library={result.library_used}, expanded={result.expanded}).",
        "units": {"length": "m", "mass": "kg", "time": "s", "angle": "rad", "up_axis": "Z", "handedness": "right"},
        "backend": {"kind": "internal", "method": "rk4", "dt": 0.01, "substeps": 1},
        "parameters": parameters,
        "state": {"scalars": [
            {"name": n, "unit": state_units.get(n, "1"), "initial": (initial_scalars or {}).get(n), "provenance": "learned" if (initial_scalars and n in initial_scalars) else "unknown"}
            for n in state_names
        ]},
        "controls": [
            {"name": c, "unit": control_units.get(c, "1"), "value": None, "provenance": "unknown"}
            for c in control_names
        ],
        "mechanisms": [{
            "id": f"discovered_{world_name}",
            "version": "1.0.0",
            "family": "discovered_ode",
            "kind": "ode",
            "description": "Equations discovered offline from observations; see evidence and limitations.",
            "inputs": [{"name": n, "value_type": "scalar", "unit": state_units.get(n, "1")} for n in state_names],
            "parameters": [],
            "derivatives": derivative_strings,
            "supported_methods": ["rk4", "semi_implicit"],
            "applicability": {"condition": "true", "scope": "within discovered feature library and observed domain"},
            "evidence": [{"id": e, "kind": "observations"} for e in (evidence_ids or ["synthetic-discovery-evidence"])],
            "limitations": [
                "Learned from finite synthetic observations; not externally validated against real-world measurements.",
                "Feature library prior: " + FEATURE_LIBRARY_PRIORS.get(result.library_used, result.library_used),
                "Only validated within the declared state/parameter/control domain.",
            ],
            "validation_scope": {
                "validated_against": ["held-out synthetic trajectories"],
                "horizon_s": validation_horizon_s,
                "methods": ["rk4"],
                "assumptions": ["state variables as listed; controls included as features where applicable"],
                "limitations": ["extrapolation outside supplied feature library and observed range is unsupported"],
            },
            "provenance": "learned",
            "enabled": True,
        }],
        "provenance": {"kind": "learned", "source": "offline sparse equation discovery", "notes": f"validation_nrmse={result.validation_nrmse}"},
    }
    return world


def pysindy_fit_polynomial(trajs: Sequence[TrajectoryData], degree: int = 2, threshold: float = 0.05) -> dict:
    """Optional reference implementation using PySINDy (native upstream) on polynomial systems."""
    import pysindy as ps
    xs, ts = [], []
    for tr in trajs:
        Xfull = np.hstack([tr.X, tr.U]) if tr.U is not None else tr.X
        xs.append(Xfull)
        ts.append(tr.t)
    model = ps.SINDy(
        feature_library=ps.PolynomialLibrary(degree=degree, include_bias=True),
        optimizer=ps.STLSQ(threshold=threshold, alpha=1e-8),
        differentiation_method=ps.FiniteDifference(),
    )
    model.fit(xs, t=ts, multiple_trajectories=True)
    return {"equations": model.equations(), "coefficients": model.coefficients().tolist(), "n_features": int(model.n_features_in_)}
