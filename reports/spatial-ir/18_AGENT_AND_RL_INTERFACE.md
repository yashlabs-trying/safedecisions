# Agent and RL Interface

## Implemented headless API (`spatial-ir/crates/spatial-ir/src/agent.rs`, parallel methods in Rapier backend)
| Conceptual operation | Implemented API |
|---|---|
| load_world | `AgentEnv::from_world(world, &SimOptions)` / `from_json`; explicit parameter/scalar overrides; validation/compilation; refuses unknown required initial state |
| observe | `observe() -> Observation{time, values, schema, noisy}` only for declared `observations` with `observable=true`; deterministic noise seeded; NO privileged state included |
| available_actions | `available_actions() -> &[ActionSpec]` (typed actions, units, bounded domains) |
| step | `step(&[ActionRequest], dt)` applies typed continuous/discrete actions, returns time, reward, termination, events, constraints_ok, explanation |
| snapshot/restore | `snapshot()/restore()` with full SimState + world fingerprint; Rapier `snapshot_bytes/restore_bytes` |
| fork | `fork()` shares immutable world/program/model via Arc, clones mutable state; zero contamination tested to 10k branches |
| simulate/batch | `simulate(&action_sequence, dt)` open-loop rollout on fork; `batch_simulate(plans, dt)` |
| evaluate_constraints | joint-distance, custom expression, nonpenetration (core bounding helper/Rapier contact penetration), spatial relationships; returns per-check residual/tolerance/message |
| get_uncertainty | uncertainty entries, unknown quantities, missing information, validation limitations, extrapolation risk |
| explain_transition | last transition record: times, dt, integrator/backend, substeps, ownership, mechanisms, events, actions, constraints_ok, diagnostics |

Privileged state is deliberately named `privileged_state()` and excluded from observations. Physical time `SimState.time`, typed actions, rewards/termination expressions where specified, seeded reproducibility, validation diagnostics, bounded `max_steps`/dt/substeps supported.

## Mathematical demonstration environment: person / bridge / lake
Worlds: `examples/worlds/bridge_lake_person.json` (base) and `bridge_lake_person_scenario_A.json` (explicit conditional assumptions); restricted Scenic-subset example also in `examples/scenes/sample.scenic`.
- Person: simplified rigid capsule (r=0.25 m, half-height 0.5 m, center z=0.95 m), mass/inertia/friction/restitution **unknown** in base world; linear/angular velocities tagged conditional standing-still assumption; discrete `standing` internal flag.
- Bridge: fixed rigid box 6×2×0.4 m (half-extents 3,1,0.2); unknown mass/friction/restitution/material in base; rigid supports, no elasticity/failure.
- Lake: region box 16×12×2 m center z=−2.5 m, surface/margin geometric region; depth tagged modeled geometric depth; **fluid density unknown**; buoyancy unsupported without it.
- Mechanisms: geometry/contact/friction/restitution via Rapier in scenario A; gravity [0,0,−9.81] owns_gravity; no fluid dynamics; no human biomechanics.
- Relationships: `person_on_bridge` on_top_of and `person_above_lake` above; observations `person_x/y/z`, `person_vz`; action `nudge_person_y` impulse (scenario A).
- Verification (`raw/bridge_lake_demo_results.json`): base world validates but missing-information reports 8 unknowns; Rapier refuses with `UnknownState("entity person: mass unknown")`. Scenario A runs 500 steps headless dt=0.002 substeps=4; final person pose z=0.949985 m (≈resting), v=0; both relationships hold (on_top_of surface gap ~−1.5e-5 m within 0.01 tolerance, horizontal overlap margin 3.25 m; above lake gap 1.70 m). Observations are pure numbers; no rendering/LLM. Explicitly no claim of safety/structural/biomechanical validity.

## Small agent learning experiment (`raw/agent_experiment_results.json`)
Two deterministic tasks, 5 episodes each per observation regime:
- **Reach target:** 1D double integrator `x'=v, v'=u`, |u|≤2 m/s², target tolerance 0.1 m and |v|<0.2 m/s, 400-step horizon, PD planner.
- **Stabilize inverted pendulum:** `theta'=omega, omega'=(g/L)sin(theta)+tau`, |tau|≤4, stabilize |theta|<0.05 rad & |omega|<0.1 rad/s, 500-step horizon, PD planner.

| Task | Regime | Success | Independently verified | False completions | Steps mean | Planning µs/episode |
|---|---|---:|---:|---:|---:|---:|
| reach_target | full_state (privileged) | 5/5 | 5/5 | 0 | 60.2 | 1.9 |
| reach_target | realistic (obs x,v + deterministic noise 0.005) | 5/5 | 5/5 | 0 | 60.2 | 2.0 |
| reach_target | partial (obs x only, finite-diff v) | 5/5 | 5/5 | 0 | 59.4 | 1.9 |
| stabilize_pendulum | full_state | 5/5 | 5/5 | 0 | 88.8 | 2.6 |
| stabilize_pendulum | realistic (theta,omega + noise 0.01) | 5/5 | 5/5 | 0 | 86.8 | 2.8 |
| stabilize_pendulum | partial (theta only, finite-diff omega) | 5/5 | 5/5 | 0 | 88.0 | 2.5 |

0 incorrect experiences admitted (admission required independent verification; false completion count 0). Privileged-state experiment reported separately and not treated as deployable. Partial observations also succeed because tasks are easy/1D and finite difference is accurate; this does **not** establish robustness under partial observability, delays, hidden modes, or high noise. No neural training, no images, deterministic planner; simulation cost is exact step count per episode.
