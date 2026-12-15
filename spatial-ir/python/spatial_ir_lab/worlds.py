"""36 synthetic mechanism-discovery environments (Level C, synthetic observations).

The discovery engine receives only TrajectoryData (t, observed X, controls U) and
metadata (state names, units, dimensions, controls, feature library). Ground truth
equations live only in this module and are used exclusively by the evaluator.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple
import numpy as np, math
from scipy.integrate import solve_ivp
from .discovery import DIM, D_ZERO, D_L, D_M, D_T, D_A, D_V, D_ACC, D_ANGVEL, TrajectoryData, dim_add, dim_mul

@dataclass
class EnvSpec:
    id: str
    category: str
    split: str
    description: str
    state_names: List[str]
    state_units: Dict[str, str]
    dims: Dict[str, DIM]
    target_dims: Dict[str, DIM]
    control_names: List[str]
    control_units: Dict[str, str]
    true_equations: Dict[str, str]
    rhs: Callable[[float, np.ndarray, np.ndarray], np.ndarray]
    n_state: int
    mult_var: List[int]  # indices of multiplicities, e.g. [2,2] means pairs; [1,1,...]
    controls_default: List[float]
    state_variation: List[float]
    noise_std: float
    delay: Optional[float]
    delay_rhs: Optional[Callable[[float, np.ndarray, np.ndarray, Callable[[float], np.ndarray]], np.ndarray]] = None
    hidden_state_dim: int = 0
    hidden_description: str = ""
    task_type: str = "parameter_fit"  # or "structure_discovery"
    expected_representable: bool = True
    expected_expansion_only: bool = False
    true_feature_terms: Optional[Dict[str, List[str]]] = None
    t_end: float = 4.0
    n_samples: int = 201
    noise_seed: int = 0

def _mk_rhs(fn):
    return fn

def _clone_rhs(rhs, n): return rhs

ENVS: List[EnvSpec] = []

def _add(env: EnvSpec):
    ENVS.append(env)

def _split(idx: int, cat_idx: int) -> str:
    # deterministic balanced split across categories: 18 dev, 18 holdout
    return "dev" if (idx % 2 == 0) else "holdout"

# Helper constructors for common variable sets ---------------------------------
base_meta = lambda names, units, dims: (names, units, dims)

# 1. FAMILIAR STRUCTURE, NEW PARAMETERS (4) ------------------------------------
def _free_fall(g, y0=5.0, v0=0.0):
    return _mk_rhs(lambda t, y, u: np.array([y[1], -g]))

_add(EnvSpec("fam_freefall_g3", "familiar_new_params", "dev", "free fall on Mars-like gravity g=3.71",
    ["y","v"], {"y":"m","v":"m/s"}, {"y":D_L,"v":D_V}, {"y":D_V,"v":D_ACC}, [], {},
    {"y":"v", "v":"-3.71"}, _free_fall(3.71), 2, [1,1], [], [1.0, 1.5], 0.0, None,
    task_type="parameter_fit", true_feature_terms={"y":["v"],"v":["1"]}, t_end=3.0, n_samples=151))

def _damped(k, c, m=1.0):
    return _mk_rhs(lambda t, y, u: np.array([y[1], -(k/m)*y[0] - (c/m)*y[1]]))

_add(EnvSpec("fam_damped_k7_c04", "familiar_new_params", "holdout", "damped oscillator k=7, c=0.4",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v", "v":"-7*x - 0.4*v"}, _damped(7.0, 0.4), 2, [1,1], [], [1.0, 1.0], 0.0, None,
    task_type="parameter_fit", true_feature_terms={"x":["v"],"v":["x","v"]}, t_end=6.0, n_samples=201))

def _harmonic(k):
    return _mk_rhs(lambda t, y, u: np.array([y[1], -k*y[0]]))

_add(EnvSpec("fam_harmonic_k12", "familiar_new_params", "dev", "undamped harmonic oscillator k=12",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v", "v":"-12*x"}, _harmonic(12.0), 2, [1,1], [], [1.0, 1.0], 0.0, None,
    task_type="parameter_fit", true_feature_terms={"x":["v"],"v":["x"]}, t_end=5.0, n_samples=201))

def _newton_cooling(k, amb):
    return _mk_rhs(lambda t, y, u: np.array([-k*(y[0]-amb)]))

_add(EnvSpec("fam_thermal_k035", "familiar_new_params", "holdout", "Newton cooling k=0.35, ambient=293 K",
    ["T"], {"T":"K"}, {"T":(0,0,0,0)}, {"T":(0,0,-1,0)}, [], {},
    {"T":"-0.35*T + 102.55"}, _newton_cooling(0.35, 293.0), 1, [1], [], [20.0], 0.0, None,
    task_type="parameter_fit", true_feature_terms={"T":["T","1"]}, t_end=8.0, n_samples=161))

# 2. FAMILIAR MECHANISMS IN UNFAMILIAR COMBINATIONS (4) -----------------------
def _spring_gravity(k, g):
    return _mk_rhs(lambda t, y, u: np.array([y[1], -(k)*y[0] - g]))

_add(EnvSpec("comb_spring_gravity", "unfamiliar_combinations", "dev", "vertical spring with gravity k=6, g=9.81",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-6*x - 9.81"}, _spring_gravity(6.0, 9.81), 2, [1,1], [], [1.0, 1.0], 0.0, None,
    task_type="parameter_fit", true_feature_terms={"x":["v"],"v":["x","1"]}, t_end=5.0))

def _damped_const_force(k, c, F):
    return _mk_rhs(lambda t, y, u: np.array([y[1], -k*y[0] - c*y[1] + F]))

_add(EnvSpec("comb_damped_drive", "unfamiliar_combinations", "holdout", "damped oscillator with constant drive",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-4*x - 0.6*v + 2.5"}, _damped_const_force(4.0, 0.6, 2.5), 2, [1,1], [], [1.0, 1.0], 0.0, None,
    task_type="parameter_fit", true_feature_terms={"x":["v"],"v":["x","v","1"]}, t_end=5.0))

def _spring_drag_gravity(k, g, c):
    return _mk_rhs(lambda t, y, u: np.array([y[1], -k*y[0] - g - c*y[1]*abs(y[1])]))

_add(EnvSpec("comb_spring_quaddrag", "unfamiliar_combinations", "dev", "spring + gravity + quadratic drag",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-5*x - 9.81 - 0.15*v*abs(v)"}, _spring_drag_gravity(5.0, 9.81, 0.15), 2, [1,1], [], [1.0, 1.0], 0.0, None,
    task_type="parameter_fit", true_feature_terms={"x":["v"],"v":["x","1","v*abs(v)"]}, t_end=4.0, expected_expansion_only=True))

def _oscillator_gravity_damping(k, c, g):
    return _mk_rhs(lambda t, y, u: np.array([y[1], -k*y[0] - c*y[1] - g]))

_add(EnvSpec("comb_osc_grav_damp", "unfamiliar_combinations", "holdout", "oscillator + linear damping + gravity",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-9*x - 0.25*v - 9.81"}, _oscillator_gravity_damping(9.0, 0.25, 9.81), 2, [1,1], [], [1.0, 1.0], 0.0, None,
    task_type="parameter_fit", true_feature_terms={"x":["v"],"v":["x","v","1"]}, t_end=4.0))

# 3. NONLINEAR MECHANISMS (4) ---------------------------------------------------
def _quad_drag(k=0.35):
    return _mk_rhs(lambda t, y, u: np.array([y[1], -k*y[1]*abs(y[1])]))

_add(EnvSpec("nonlin_quad_drag", "nonlinear", "dev", "pure quadratic drag v'=-0.35*v|v| (extended library)",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-0.35*v*abs(v)"}, _quad_drag(0.35), 2, [1,1], [], [1.0, 1.0], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"x":["v"],"v":["v*abs(v)"]}, t_end=5.0, expected_representable=False, expected_expansion_only=True))

def _pendulum(g=9.81, L=1.0, c=0.15):
    return _mk_rhs(lambda t, y, u: np.array([y[1], -(g/L)*np.sin(y[0]) - c*y[1]]))

_add(EnvSpec("nonlin_pendulum_damped", "nonlinear", "holdout", "damped nonlinear pendulum",
    ["theta","omega"], {"theta":"rad","omega":"rad/s"}, {"theta":D_A,"omega":D_ANGVEL}, {"theta":D_ANGVEL,"omega":D_ACC},
    [], {}, {"theta":"omega","omega":"-9.81*sin(theta) - 0.15*omega"}, _pendulum(), 2, [1,1], [], [0.7, 0.7], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"theta":["omega"],"omega":["sin(theta)","omega"]}, t_end=6.0))

def _cubic_spring(k=1.0, b=0.8):
    return _mk_rhs(lambda t, y, u: np.array([y[1], -k*y[0] - b*y[0]**3]))

_add(EnvSpec("nonlin_cubic_spring", "nonlinear", "dev", "Duffing-like cubic spring (outside initial polynomial degree 2; expansion x^3)",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-1*x - 0.8*x^3"}, _cubic_spring(), 2, [1,1], [], [1.2, 1.0], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"x":["v"],"v":["x","x^3"]}, t_end=5.0, expected_representable=False, expected_expansion_only=True))

def _quadratic_potential(k=0.9, b=0.4):
    return _mk_rhs(lambda t, y, u: np.array([y[1], -k*y[0] - b*y[0]**2 - 0.2*y[1]]))

_add(EnvSpec("nonlin_quad_potential", "nonlinear", "holdout", "asymmetric quadratic potential with weak damping",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-0.9*x - 0.4*x^2 - 0.2*v"}, _quadratic_potential(), 2, [1,1], [], [1.0, 1.0], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"x":["v"],"v":["x","x*x","v"]}, t_end=5.0))

# 4. HIDDEN PHYSICAL STATE (5) --------------------------------------------------
def _hidden_osc(dummy=0.0):
    # observed x,v ; latent z with z' = -0.3 z, v' = -4 x - 0.2 v + 1.5 z
    return _mk_rhs(lambda t, y, u: np.array([y[1], -4.0*y[0] - 0.2*y[1] + 1.5*y[2], -0.3*y[2]]))

_add(EnvSpec("hidden_latent_force_state", "hidden_state", "dev", "unobserved latent force state z coupled into observed acceleration",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-4*x - 0.2*v + 1.5*z (z hidden, z'=-0.3*z)"}, _hidden_osc(), 2, [1,1], [], [1.0, 1.0], 0.0, None,
    hidden_state_dim=1, hidden_description="latent state z with z'=-0.3z coupled as +1.5z", task_type="hidden_state",
    true_feature_terms={"x":["v"],"v":["x","v","z(hidden)"]}, t_end=5.0))

def _hidden_toggle():
    # observed x,v; latent mode toggles at t=2.0; force changes
    def rhs(t, y, u):
        h = 1.0 if t < 2.0 else -1.0
        return np.array([y[1], -3.0*y[0] - 0.1*y[1] + 2.0*h])
    return _mk_rhs(rhs)

_add(EnvSpec("hidden_actuator_mode", "hidden_state", "holdout", "unobserved actuator mode changes at t=2 s (history-dependent)",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-3*x - 0.1*v + 2*h(t) (h hidden step at 2s)"}, _hidden_toggle(), 2, [1,1], [], [1.0, 1.0], 0.0, None,
    hidden_state_dim=0, hidden_description="hidden two-state actuator mode toggled at t=2s (history/time dependent, no integrated latent variable)", task_type="hidden_state",
    true_feature_terms={"x":["v"],"v":["x","v","h(t)"]}, t_end=4.0))

def _hidden_unobserved_velocity():
    # observed x only; true x'' = -k x - c x' ; hidden velocity state
    return _mk_rhs(lambda t, y, u: np.array([y[1], -5.0*y[0] - 0.15*y[1]]))

_add(EnvSpec("hidden_unobserved_velocity", "hidden_state", "dev", "position-only observation of a damped oscillator (velocity hidden)",
    ["x"], {"x":"m"}, {"x":D_L}, {"x":D_V}, [], {},
    {"x":"v (v hidden; v'=-5*x-0.15*v)"}, _hidden_unobserved_velocity(), 1, [2], [], [1.0], 0.0, None,
    hidden_state_dim=1, hidden_description="unobserved velocity; state augmentation can recover it from dx/dt", task_type="hidden_state",
    true_feature_terms={"x":["v(hidden)"]}, t_end=5.0, expected_representable=True))

def _hidden_temperature_friction():
    # T hidden, slowly varying friction torque; angle/omega observed
    def rhs(t, y, u):
        T = y[2]
        mu = 0.02 + 0.15 * (T / 100.0)
        return np.array([y[1], -0.05 * mu * y[1], -0.05*(y[2]-300.0) + 2.0*abs(y[1])])
    return _mk_rhs(rhs)

_add(EnvSpec("hidden_temp_friction", "hidden_state", "holdout", "observed rotation affected by unobserved temperature-dependent friction state",
    ["theta","omega"], {"theta":"rad","omega":"rad/s"}, {"theta":D_A,"omega":D_ANGVEL}, {"theta":D_ANGVEL,"omega":D_ACC}, [], {},
    {"theta":"omega","omega":"-0.05*mu(T)*omega (T hidden)"}, _hidden_temperature_friction(), 2, [1,1], [], [0.7, 0.7], 0.0, None,
    hidden_state_dim=1, hidden_description="latent temperature T affects friction", task_type="hidden_state",
    true_feature_terms={"theta":["omega"],"omega":["omega","T(hidden)"]}, t_end=5.0))

def _hidden_mass():
    # observed x,v, applied force u; hidden mass m (parameter, not state)
    return _mk_rhs(lambda t, y, u: np.array([y[1], (u[0] - 2.0*y[1]) / 3.2]))

_add(EnvSpec("hidden_mass_parameter", "hidden_state", "dev", "known applied force with unknown inertial mass (parameter, not latent state)",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, ["F"], {"F":"N"},
    {"x":"v","v":"(F - 2.0*v)/3.2"}, _hidden_mass(), 2, [1,1], [1.0], [1.0, 1.0], 0.0, None,
    hidden_state_dim=0, hidden_description="unknown constant mass parameter with known applied force; parameter estimation category, not latent-state discovery",
    task_type="parameter_fit_with_control", true_feature_terms={"x":["v"],"v":["F","v"]}, t_end=4.0))

# 5. CONTROLLED MOTION (4) ------------------------------------------------------
def _double_integrator():
    return _mk_rhs(lambda t, y, u: np.array([y[1], u[0]]))

_add(EnvSpec("ctrl_double_integrator", "controlled_motion", "dev", "double integrator with acceleration control",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, ["a"], {"a":"m/s^2"},
    {"x":"v","v":"a"}, _double_integrator(), 2, [1,1], [0.5], [1.0, 1.0], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"x":["v"],"v":["a"]}, t_end=4.0))

def _controlled_oscillator():
    return _mk_rhs(lambda t, y, u: np.array([y[1], -8.0*y[0] - 0.3*y[1] + u[0]/2.0]))

_add(EnvSpec("ctrl_damped_osc", "controlled_motion", "holdout", "controlled damped oscillator with force input",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, ["u"], {"u":"N"},
    {"x":"v","v":"-8*x - 0.3*v + 0.5*u"}, _controlled_oscillator(), 2, [1,1], [1.0], [1.0, 1.0], 0.0, None,
    task_type="parameter_fit_with_control", true_feature_terms={"x":["v"],"v":["x","v","u"]}, t_end=4.0))

def _first_order_control():
    return _mk_rhs(lambda t, y, u: np.array([-1.5*y[0] + 0.8*u[0]]))

_add(EnvSpec("ctrl_first_order", "controlled_motion", "dev", "first-order controlled resource/state with input actuator",
    ["x"], {"x":"1"}, {"x":D_ZERO}, {"x":D_ANGVEL}, ["u"], {"u":"1"},
    {"x":"-1.5*x + 0.8*u"}, _first_order_control(), 1, [1], [0.7], [1.0], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"x":["x","u"]}, t_end=5.0))

def _controlled_pendulum():
    return _mk_rhs(lambda t, y, u: np.array([y[1], -9.81*np.sin(y[0]) - 0.1*y[1] + u[0]]))

_add(EnvSpec("ctrl_pendulum_torque", "controlled_motion", "holdout", "nonlinear pendulum with torque control",
    ["theta","omega"], {"theta":"rad","omega":"rad/s"}, {"theta":D_A,"omega":D_ANGVEL}, {"theta":D_ANGVEL,"omega":D_ACC}, ["tau"], {"tau":"rad/s^2"},
    {"theta":"omega","omega":"-9.81*sin(theta) - 0.1*omega + tau"}, _controlled_pendulum(), 2, [1,1], [0.3], [0.6, 0.6], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"theta":["omega"],"omega":["sin(theta)","omega","tau"]}, t_end=5.0))

# 6. COUPLED DYNAMICAL SYSTEMS (4) ---------------------------------------------
# x1,x2 positions, v1,v2 velocities
COUPLED_STATE = ["x1","x2","v1","v2"]
COUPLED_UNITS = {"x1":"m","x2":"m","v1":"m/s","v2":"m/s"}
COUPLED_DIMS = {"x1":D_L,"x2":D_L,"v1":D_V,"v2":D_V}
COUPLED_TDIMS = {"x1":D_V,"x2":D_V,"v1":D_ACC,"v2":D_ACC}
def _coupled_osc(k1=3.0,k2=5.0,kc=2.0,c1=0.1,c2=0.15):
    return _mk_rhs(lambda t, y, u: np.array([y[2], y[3], -k1*y[0]-kc*(y[0]-y[1])-c1*y[2], -k2*y[1]-kc*(y[1]-y[0])-c2*y[3]]))
_add(EnvSpec("coupled_oscillators", "coupled_systems", "dev", "two masses coupled by a spring with damping",
    COUPLED_STATE, COUPLED_UNITS, COUPLED_DIMS, COUPLED_TDIMS, [], {},
    {"x1":"v1","x2":"v2","v1":"-5*x1 + 2*x2 - 0.1*v1","v2":"2*x1 - 7*x2 - 0.15*v2"}, _coupled_osc(), 4, [1,1,1,1], [], [1.0,1.2,1.0,1.2], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"x1":["v1"],"x2":["v2"],"v1":["x1","x2","v1"],"v2":["x1","x2","v2"]}, t_end=5.0, n_samples=251))

def _coupled_decay():
    # E1' = -a E1 + b E2 ; E2' = a E1 - (b+c) E2
    return _mk_rhs(lambda t, y, u: np.array([-0.6*y[0] + 0.25*y[1], 0.6*y[0] - 0.35*y[1]]))
_add(EnvSpec("coupled_resource_transfer", "coupled_systems", "holdout", "two-compartment resource/energy transfer",
    ["E1","E2"], {"E1":"J","E2":"J"}, {"E1":(2,1,-2,0),"E2":(2,1,-2,0)}, {"E1":(2,1,-3,0),"E2":(2,1,-3,0)}, [], {},
    {"E1":"-0.6*E1 + 0.25*E2","E2":"0.6*E1 - 0.35*E2"}, _coupled_decay(), 2, [1,1], [], [10.0, 4.0], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"E1":["E1","E2"],"E2":["E1","E2"]}, t_end=8.0, n_samples=201))

def _predator_prey():
    return _mk_rhs(lambda t, y, u: np.array([1.1*y[0] - 0.4*y[0]*y[1], -0.7*y[1] + 0.2*y[0]*y[1]]))
_add(EnvSpec("coupled_nonlinear_predator_prey", "coupled_systems", "dev", "Lotka-Volterra coupled nonlinear population dynamics",
    ["prey","pred"], {"prey":"1","pred":"1"}, {"prey":D_ZERO,"pred":D_ZERO}, {"prey":D_ANGVEL,"pred":D_ANGVEL}, [], {},
    {"prey":"1.1*prey - 0.4*prey*pred","pred":"-0.7*pred + 0.2*prey*pred"}, _predator_prey(), 2, [1,1], [], [2.0, 1.0], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"prey":["prey","prey*pred"],"pred":["pred","prey*pred"]}, t_end=8.0))

def _coupled_thermal():
    # T1,T2 with ambient coupling
    return _mk_rhs(lambda t, y, u: np.array([-0.5*(y[0]-y[1]) - 0.05*(y[0]-300.0), 0.5*(y[0]-y[1]) - 0.1*(y[1]-300.0)]))
_add(EnvSpec("coupled_thermal", "coupled_systems", "holdout", "two-body thermal exchange with ambient losses",
    ["T1","T2"], {"T1":"K","T2":"K"}, {"T1":D_ZERO,"T2":D_ZERO}, {"T1":D_ANGVEL,"T2":D_ANGVEL}, [], {},
    {"T1":"-0.55*T1 + 0.5*T2 + 15","T2":"0.5*T1 - 0.6*T2 + 30"}, _coupled_thermal(), 2, [1,1], [], [15.0, 10.0], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"T1":["T1","T2","1"],"T2":["T1","T2","1"]}, t_end=8.0))

# 7. NOISY OBSERVATIONS (4) -----------------------------------------------------
_add(EnvSpec("noisy_damped", "noisy_measurements", "dev", "damped oscillator with additive Gaussian measurement noise",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-6*x - 0.3*v"}, _damped(6.0,0.3), 2, [1,1], [], [1.0,1.0], 0.03, None,
    task_type="parameter_fit", true_feature_terms={"x":["v"],"v":["x","v"]}, t_end=5.0, n_samples=201))
_add(EnvSpec("noisy_freefall", "noisy_measurements", "holdout", "free fall with measured position noise",
    ["y","v"], {"y":"m","v":"m/s"}, {"y":D_L,"v":D_V}, {"y":D_V,"v":D_ACC}, [], {},
    {"y":"v","v":"-9.81"}, _free_fall(9.81), 2, [1,1], [], [1.0,1.0], 0.04, None,
    task_type="parameter_fit", true_feature_terms={"y":["v"],"v":["1"]}, t_end=3.0, n_samples=201))
_add(EnvSpec("noisy_harmonic", "noisy_measurements", "dev", "harmonic oscillator with noisy state and velocity observations",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-10*x"}, _harmonic(10.0), 2, [1,1], [], [1.0,1.0], 0.02, None,
    task_type="parameter_fit", true_feature_terms={"x":["v"],"v":["x"]}, t_end=5.0, n_samples=251))
_add(EnvSpec("noisy_pendulum", "noisy_measurements", "holdout", "damped pendulum with angle/angular-velocity noise",
    ["theta","omega"], {"theta":"rad","omega":"rad/s"}, {"theta":D_A,"omega":D_ANGVEL}, {"theta":D_ANGVEL,"omega":D_ACC}, [], {},
    {"theta":"omega","omega":"-9.81*sin(theta) - 0.15*omega"}, _pendulum(), 2, [1,1], [], [0.7,0.7], 0.02, None,
    task_type="structure_discovery", true_feature_terms={"theta":["omega"],"omega":["sin(theta)","omega"]}, t_end=5.0, n_samples=251))

# 8. DELAYED EFFECTS (3) --------------------------------------------------------
# Implemented as a known time-dependent forcing (observable time not in candidate features) or delayed feedback.
def _delayed_spring_rhs(t, y, u, hist):
    x_d = hist(t)[0]
    return np.array([y[1], -4.0*x_d - 0.2*y[1]])

_add(EnvSpec("delay_spring_feedback", "delayed_effects", "dev", "spring force delayed by tau=0.5 s (non-Markov in x,v)",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-4*x(t-0.5) - 0.2*v"}, _mk_rhs(lambda t,y,u: np.array([y[1], -4.0*y[0] - 0.2*y[1]])), 2, [1,1], [], [1.0,1.0], 0.0, 0.5,
    delay_rhs=_delayed_spring_rhs, hidden_state_dim=0, hidden_description="requires history buffer of x for delay tau=0.5s", task_type="delayed", true_feature_terms={"x":["v"],"v":["x(t-tau)","v"]}, t_end=5.0))
def _delayed_thermal_rhs(t, y, u, hist):
    x_d = hist(t)[0]
    return np.array([-0.4*(y[0] - x_d*0.5 - 300.0*0.5)])
_add(EnvSpec("delay_thermal", "delayed_effects", "holdout", "thermal response with delayed sensor feedback",
    ["T"], {"T":"K"}, {"T":D_ZERO}, {"T":D_ANGVEL}, [], {},
    {"T":"-0.4*(T - 0.5*T(t-0.7) - 150)"}, _mk_rhs(lambda t,y,u: np.array([-0.4*(y[0]-293.0)])), 1, [1], [], [15.0], 0.0, 0.7,
    delay_rhs=_delayed_thermal_rhs, hidden_state_dim=0, hidden_description="delay tau=0.7s in sensor feedback", task_type="delayed", true_feature_terms={"T":["T","T(t-tau)","1"]}, t_end=8.0))
def _delayed_force_time(t, y, u):
    # time-varying external force with onset at t=2.5s (no state records the schedule)
    F = 0.0 if t < 2.5 else 2.0
    return np.array([y[1], -3.0*y[0] - 0.1*y[1] + F])
_add(EnvSpec("delay_scheduled_force", "delayed_effects", "dev", "external force scheduled at t=2.5 s; not representable in observed state",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-3*x - 0.1*v + 2*heaviside(t-2.5)"}, _delayed_force_time, 2, [1,1], [], [1.0,1.0], 0.0, 2.5,
    hidden_state_dim=0, hidden_description="scheduled delayed force requiring time/event state (not an integrated latent variable)", task_type="delayed", true_feature_terms={"x":["v"],"v":["x","v","F(t)"]}, t_end=4.5))

# 9. MECHANISMS OUTSIDE INITIAL FEATURE LIBRARY (4) ----------------------------
# 9a. x*sin(x) with x angle: theta'' = -k theta - c omega + b sin(theta)*? ; choose theta''=-0.8*theta*sin(theta) - 0.1*omega (angle*sin(angle) dimension Angle; extended has no theta*sin(theta); expanded pool does not add n*sin(n) (we only add n*sin(m) for angle m including i=j? loop adds n*sin(m) for each i,j when dims[m] angle-like: for n=theta,m=theta -> theta*sin(theta) IS in pool!). So expansion discovers it. Good as expansion-success.
def _nonlin_angle_sin():
    return _mk_rhs(lambda t, y, u: np.array([y[1], -1.2*y[0]*np.sin(y[0]) - 0.15*y[1]]))
_add(EnvSpec("outside_angle_sin_product", "outside_library", "dev", "nonlinear restoring torque -1.2*theta*sin(theta) (outside initial library; expansion composition)",
    ["theta","omega"], {"theta":"rad","omega":"rad/s"}, {"theta":D_A,"omega":D_ANGVEL}, {"theta":D_ANGVEL,"omega":D_ACC}, [], {},
    {"theta":"omega","omega":"-1.2*theta*sin(theta) - 0.15*omega"}, _nonlin_angle_sin(), 2, [1,1], [], [0.9,0.7], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"theta":["omega"],"omega":["theta*sin(theta)","omega"]}, t_end=5.0, expected_representable=False, expected_expansion_only=True))
# 9b. omega^2 * sin(theta) not in expanded pool (pool has theta*sin(theta), omega*sin(theta), sin*cos; not omega^2*sin)
def _outside_omega2_sin():
    return _mk_rhs(lambda t, y, u: np.array([y[1], -0.8*np.sin(y[0]) - 0.12*(y[1]**2)*np.sin(y[0])]))
_add(EnvSpec("outside_omega2_sin", "outside_library", "holdout", "velocity-squared nonlinearity omega^2*sin(theta) outside expanded composition pool",
    ["theta","omega"], {"theta":"rad","omega":"rad/s"}, {"theta":D_A,"omega":D_ANGVEL}, {"theta":D_ANGVEL,"omega":D_ACC}, [], {},
    {"theta":"omega","omega":"-0.8*sin(theta) - 0.30*omega^2*sin(theta)"}, _mk_rhs(lambda t, y, u: np.array([y[1], -0.8*np.sin(y[0]) - 0.30*(y[1]**2)*np.sin(y[0])])), 2, [1,1], [], [0.9,0.9], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"theta":["omega"],"omega":["sin(theta)","omega*omega*sin(theta)"]}, t_end=5.0, expected_representable=False))
# 9c. exp(-theta^2)*omega discoverable via expansion pool n*exp(-m^2)
def _outside_expdamp():
    return _mk_rhs(lambda t, y, u: np.array([y[1], -np.sin(y[0]) - 0.2*y[1]*np.exp(-y[0]**2)]))
_add(EnvSpec("outside_exp_damping", "outside_library", "dev", "angle-dependent exponential damping -0.2*omega*exp(-theta^2) (expansion composition)",
    ["theta","omega"], {"theta":"rad","omega":"rad/s"}, {"theta":D_A,"omega":D_ANGVEL}, {"theta":D_ANGVEL,"omega":D_ACC}, [], {},
    {"theta":"omega","omega":"-sin(theta) - 0.2*omega*exp(-theta^2)"}, _outside_expdamp(), 2, [1,1], [], [0.9,0.5], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"theta":["omega"],"omega":["sin(theta)","omega*exp(-theta^2)"]}, t_end=5.0, expected_representable=False, expected_expansion_only=True))
# 9d. relay/conditional feedback unsupported by expression library
def _outside_relay():
    def rhs(t, y, u):
        F = 1.5 if y[0] > 0.0 else -1.5
        return np.array([y[1], -2.0*y[0] - 0.2*y[1] + F])
    return _mk_rhs(rhs)
_add(EnvSpec("outside_conditional_feedback", "outside_library", "holdout", "conditional/relay feedback sign(x) not in candidate feature library",
    ["x","v"], {"x":"m","v":"m/s"}, {"x":D_L,"v":D_V}, {"x":D_V,"v":D_ACC}, [], {},
    {"x":"v","v":"-2*x - 0.2*v + 1.5*sign(x)"}, _outside_relay(), 2, [1,1], [], [1.0,0.5], 0.0, None,
    task_type="structure_discovery", true_feature_terms={"x":["v"],"v":["x","v","sign(x)"]}, t_end=5.0, expected_representable=False))

# Sanity check counts.
if len(ENVS) != 36:
    raise RuntimeError(f"expected 36 environments, got {len(ENVS)}")
# Normalize splits to guarantee 18/18.
for i, e in enumerate(ENVS):
    e.split = "dev" if i < 18 else "holdout"


def env_by_id(env_id: str) -> EnvSpec:
    for e in ENVS:
        if e.id == env_id: return e
    raise KeyError(env_id)


def simulate_env(env: EnvSpec, n_trajs: int, seed: int = 0, dt_sample: Optional[float] = None,
                 noise: Optional[float] = None, subset_n: Optional[int] = None,
                 samples: Optional[int] = None) -> List[TrajectoryData]:
    """Generate synthetic trajectories with solve_ivp (or delayed Euler)."""
    rng = np.random.default_rng(seed)
    if samples is not None:
        n_samples = max(4, int(samples))
    else:
        n_samples = env.n_samples if subset_n is None else max(8, min(env.n_samples, subset_n))
    dt_sample = env.t_end / (env.n_samples - 1) if dt_sample is None else dt_sample
    times = np.linspace(0.0, env.t_end, n_samples)
    n_state = env.n_state + env.hidden_state_dim
    out: List[TrajectoryData] = []
    for k in range(n_trajs):
        # initial observed state
        y0_obs = np.array([(rng.random() * 2.0 - 1.0) * s + (0.0 if i >= 2 or env.n_state == 1 else 0.0) for i, s in enumerate(env.state_variation)])
        if env.n_state == 2 and env.mult_var == [2,2] and not env.state_names[0].startswith("theta"):
            # oscillator pairs: start with plausible amplitudes
            y0_obs = np.array([rng.uniform(0.5, 1.5), rng.uniform(-1.0, 1.0)])
        elif env.state_names[0] == "theta":
            y0_obs = np.array([rng.uniform(-0.9, 0.9), rng.uniform(-0.6, 0.6)])
        elif env.state_names[0] in ("T", "T1"):
            y0_obs = np.array([300.0 + rng.uniform(-30, 30) if n == "T" else 300.0 + rng.uniform(-20, 20) for n in env.state_names])
        elif env.state_names[0] in ("E1", "E2"):
            y0_obs = np.array([rng.uniform(2, 10), rng.uniform(1, 6)])
        elif env.state_names[0] == "prey":
            y0_obs = np.array([rng.uniform(1.0, 3.0), rng.uniform(0.5, 2.0)])
        elif env.state_names[0].startswith("x") and len(env.state_names) == 4:
            y0_obs = np.array([rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5), rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)])
        else:
            y0_obs = y0_obs + (0.0 if env.state_names[0] not in ("y",) else 5.0)
        # hidden initial states
        y0_hidden = rng.uniform(-1.0, 1.0, size=env.hidden_state_dim)
        if env.id == "hidden_latent_force_state":
            y0_hidden = np.array([rng.uniform(-2.0, 2.0)])
        elif env.id == "hidden_temp_friction":
            y0_hidden = np.array([300.0 + rng.uniform(-40, 40)])
        elif env.id == "hidden_unobserved_velocity":
            y0_hidden = np.array([rng.uniform(-1.5, 1.5)])
            # state is [x, v] in truth; observed is x only
        y_full0 = np.concatenate([y0_obs, y0_hidden]) if env.id != "hidden_unobserved_velocity" else np.array([y0_obs[0], y0_hidden[0]])
        controls = np.array(env.controls_default, dtype=float)
        if env.control_names:
            controls = controls * rng.uniform(0.6, 1.5, size=len(env.control_names)) * rng.choice([-1.0, 1.0], size=len(env.control_names))
        # Convert theta IC etc.
        if env.id in ("nonlin_pendulum_damped", "ctrl_pendulum_torque", "outside_omega2_sin", "outside_angle_sin_product", "outside_exp_damping", "noisy_pendulum"):
            y_full0[0] = rng.uniform(-0.9, 0.9)
            y_full0[1] = rng.uniform(-0.6, 0.6)
        if env.delay is not None and env.delay_rhs is not None:
            # Fine fixed-step Euler with history buffer (delay model).
            h = 0.002
            n_steps = int(round(env.t_end / h))
            hist_t: List[float] = []
            hist_y: List[np.ndarray] = []
            y = y_full0.copy()
            samples = []
            next_idx = 0
            def hist_fn(tt):
                # linear interp in stored history
                if not hist_t: return y_full0
                if tt <= hist_t[0]: return hist_y[0]
                if tt >= hist_t[-1]: return hist_y[-1]
                j = int((tt - 0.0) / h)
                j = max(0, min(j, len(hist_y) - 2))
                frac = (tt - hist_t[j]) / max(h, 1e-12)
                return hist_y[j] * (1 - frac) + hist_y[j + 1] * frac
            for step_i in range(n_steps + 1):
                tcur = step_i * h
                hist_t.append(tcur); hist_y.append(y.copy())
                while next_idx < len(times) and tcur >= times[next_idx] - 1e-12:
                    samples.append(y[:y0_obs.shape[0]].copy()); next_idx += 1
                if step_i == n_steps: break
                # Euler step using delayed/history rhs
                def delayed_rhs(tt, yy, uu, hist):
                    return env.delay_rhs(tt, yy, uu, hist)
                dy = env.delay_rhs(tcur, y, controls, hist_fn)
                y = y + h * dy
            X = np.array(samples[:len(times)])
        else:
            def f(t, y):
                if env.id == "hidden_unobserved_velocity":
                    return env.rhs(t, y, controls)
                return env.rhs(t, y, controls)
            sol = solve_ivp(f, (0.0, env.t_end), y_full0, t_eval=times, method="RK45", rtol=1e-9, atol=1e-11)
            if not sol.success:
                raise RuntimeError(f"simulation failed for {env.id}: {sol.message}")
            Yfull = sol.y.T
            if env.id == "hidden_unobserved_velocity":
                X = Yfull[:, :1]  # observe x only
            else:
                X = Yfull[:, :env.n_state]
        # Add measurement noise if requested / env noise.
        ns = env.noise_std if noise is None else noise
        if ns > 0.0:
            X = X + rng.normal(0.0, ns, size=X.shape)
            if env.id == "hidden_unobserved_velocity":
                pass
        U = np.tile(controls, (len(times), 1)) if env.control_names else None
        out.append(TrajectoryData(t=times.copy(), X=X, U=U, meta={"env_id": env.id, "traj": k, "synthetic": True}))
    return out


def truth_possible_terms(env: EnvSpec, library: str) -> List[str]:
    return []
