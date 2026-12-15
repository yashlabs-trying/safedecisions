# Rapier Backend Integration

## Pinned dependency and build
- `rapier3d = "=0.36.1"` (release commit `475caa3ff4646fd9a796b67d14116256f4962bc7`), features `serde-serialize` + `enhanced-determinism`; bincode 1.3 snapshots. Built for Apple M5 arm64 CPU.
- Precision: pinned crate build uses **f32** (`Real=f32`); world `backend.precision` must be `"f32"` or compile refuses. No `f64` claim.

## Ownership contract
- Spatial IR owns entity/geometry/material definitions, actions, mechanism declarations, validation, observations, provenance, uncertainty, validation scope.
- Rapier owns rigid-body poses/velocities, contact generation, impulses, joints, solver state.
- Gravity applied once: if `backend.owns_gravity` true, Rapier gravity used; a non-backend-owned gravity mechanism is rejected by validation as `double_gravity`. If `owns_gravity` false with Rapier, gravity vector supplied zero and explicit force mechanisms apply forces (warning recorded).
- Rapier backend explicitly rejects enabled scalar ODE mechanisms, algebraic mechanisms, event mechanisms, scalar world-state variables, non-uniform scale, unknown required masses/inertia/velocities/friction/restitution, and unsupported shapes (Point/Line/Plane colliders skipped with no collision; Mesh/Convex/Compound supported).
- Unknown means unknown: friction/restitution/mass/inertia/linear+angular velocities must be explicit known values for colliding/dynamic entities; missing → `UnknownState` error (verified bridge-lake base world refuses mass unknown).

## Compilation details (`crates/spatial-ir-rapier/src/lib.rs`)
- Bodies: dynamic/kinematic/fixed from EntityKind; pose from frame hierarchy composed with local transform, optional `position`/`orientation` overrides converted to SI; quaternions scalar-first → glam.
- Mass/inertia: `MassProperties::with_inertia_matrix(com, mass, Mat3)` (symmetric eigen decomposition); explicitly set on inserted body and **`recompute_mass_properties_from_colliders` called at compile** because Rapier 0.36 defers effective mass updates to next step (fix found via impulse-from-rest bug; now impulse 4 N·s on 2 kg → exactly 2 m/s).
- Colliders: sphere/cuboid/capsule_z/cylinder (rotated Y→Z)/convex_hull/trimesh; compound flattened into child colliders with local poses; colliders density 0 and explicit body mass properties; friction/restitution required; sensor flag; collision groups not exposed.
- Joints: fixed/revolute/spherical/prismatic with local anchors/axes/limits/motors (velocity/position, force limit, contacts enabled). Motor factor semantics preserved: low factor=1 did not track target velocity; factor=1000 gave expected articulated/prismatic kinematics within tolerance (documented as backend tuning, not hidden state).
- Force mechanisms: compiled AST evaluated each substep with target `pos/vel/mass/gravity/dt`, controls, discrete, parameters, bindings; forces reset each substep (`reset_forces`) before applying external force, action extra force and mechanism forces. No double application with gravity (validation + ownership).
- Actions: SetControl, SetDiscrete, ApplyImpulse (optional local point), SetVelocity, SetForce; SetScalar explicitly unsupported in Rapier. Bounds/units checked.
- Discrete updates: bool/int discrete targets supported; unsupported targets error.

## Scenario results
`raw/physics_bench_results.json`: **19/19** Rapier scenarios passed: free-fall gravity, projectile, bounce apex restitution 0.8 (apex 1.3484 vs analytic 1.352, 0.31% error), elastic collision e=1 (exact velocity exchange), inelastic e=0 (common v), partial e=0.5 (relative separation), Coulomb slide μ=0.5 (distance 0.91706 vs analytic 0.91743), 30° incline μ=0.2 (distance 2.3087 vs 2.3082), 3-box stack (heights 0.2498/0.7489/1.2485 vs 0.25/0.75/1.25, penetration 0), box drop rest, revolute pendulum period 2.01512 s vs analytic nonlinear 2.01108 s (0.20%), 2-link articulated motor (1.8% center trajectory error at factor 1000), prismatic motor (0.05%), viscous drag force mechanism exp decay, spring+damping force mechanism damped oscillator, impulse action, constant force action, fixed joint pair distance residual, observation schema. Bridge-lake scenario A runs 500 steps headless with contact constraints holding.

## Snapshots and branching
- `PhysicsWorld` serialized with bincode (Rapier serde skips pipeline/workspace fields; bodies/colliders/broad+narrow phase/islands/joints/soft bodies plus backend controls/discrete/extra force/RNG/step count/time saved) and model fingerprint string. `restore_bytes` rejects snapshot from a different world/mechanism revision (`StaleCertificate`).
- Snapshot qualification (`raw/snapshot_rapier_qualification.json`): bounce after contact, pendulum after joint motion, impulse after action — byte-exact deterministic replay, repeated restore byte-exact, parent uncontaminated, stale revision rejected. Snapshot sizes 2.5–4.0 KB.
- Branch bench (`raw/branch_rapier_results.json`, release): 10/100/1000/10,000 branches, snapshot ~1.5–10.6 µs, ~3,284 bytes/branch, fork/restore deterministic byte-exact, zero parent contamination.
- Do not claim bitwise cross-platform determinism without testing: only same-build Apple M5 byte-exact replay tested; enhanced-determinism feature enabled, f32 caveat retained.

## Performance and limitations
- Native Rapier bounce 50k steps: median 3.92M steps/s (best 4.89M), RSS ~2.8 MB; Spatial IR Rapier same scene median 1.68M steps/s (best 1.81M), RSS ~6.3 MB, compile ~0.46 ms. Same scene both headless; overhead is IR compile/action/observe bookkeeping, not a headless-vs-render advantage.
- Limitations: f32; no scalar ODE/event execution in Rapier backend; no full MJCF/URDF import; contact penetration via Rapier solver only; friction/restitution combine rules use Rapier defaults (tested with matched coefficients); rotational dynamics not available in core particle fallback.
