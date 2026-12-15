# MuJoCo Comparison

## Pin and architecture inspected
MuJoCo 4.1.0 wheel + source tree commit `dbaabde385367d41c3668c3520deff8b5c6ae80c` (Apache-2.0). Source: 101 C files under `src/engine` (primitive/convex/gjk/sdf collision, constraint solver, smooth dynamics, sensors) plus `mjModel`/`mjData` C API, Python bindings in `python/mujoco`. Headless native execution uses `mujoco.MjModel.from_xml_string` + `mj_step` with no renderer.

## Independent comparisons executed (native MuJoCo vs our Rapier/Spatial IR, CPU headless)
- **Pendulum** (hinge about Y, sphere mass 1 kg at 1 m, amplitude 0.2 rad, damping 0):
  MuJoCo period **2.015111 s**; Spatial IR→Rapier revolute period **2.015115 s**; relative diff **2.3e-6**; analytic nonlinear approximation `2π√(L/g)(1+A²/16)=2.011082 s` (difference ~0.2% from finite-amplitude higher-order term, within predeclared 15% tolerance).
- **Sliding friction** (box μ=0.5, v0=3 m/s, gravity 9.81):
  MuJoCo distance at analytic stop time 0.5*g*μ: **0.916208 m**; Spatial IR→Rapier **0.917058 m**; analytic **0.917431 m**; Rapier–MuJoCo relative diff **0.093%** within 25% tolerance.
- **Throughput:** native MuJoCo pendulum 50,000 steps at dt=0.001 via Python loop 0.051 s (~975k steps/s, includes Python overhead), process RSS ~50 MB; Spatial IR→Rapier pendulum 50,000 steps ~470k steps/s, RSS ~3.7 MB; different solver/model/overhead — not an equivalent-fidelity performance claim.

## What MuJoCo contributes / does not solve
- Provides strong articulated-body/generalized-coordinate and contact reference; useful independent check of contact/joint dynamics and numerical integration.
- MuJoCo's friction/contact models and integrator differ from Rapier; we compare meaningful physical metrics (period, stopping distance, apex) not pointwise trajectories. Agreement is evidence, not proof of real-world fidelity.
- MuJoCo is **not** a mandatory dependency: no Rust/Python runtime path requires it; no complete Spatial IR→MJCF translator was implemented (only hand-built equivalent reference models for tests). Full MJCF translation, actuators beyond simple joints, soft contacts, and tendon/wrap constraints remain unsupported.
