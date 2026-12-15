# Unified Architecture

## Canonical representation
Spatial IR is the single canonical world model: **W = (E, G, S, A, M, C, R, O, U)** — entities, geometry/reference frames, persistent continuous/discrete state, typed actions/controls, executable mechanisms, constraints/joints/invariants, spatial relationships, observations, and uncertainty/evidence/validation scope. Every importer, discovered equation and backend world compiles into or from this representation. Backend state ownership is explicit so no world is simulated by six incompatible models.

## Layer diagram
```
 structured JSON ─┐
 Scenic subset  ──┼─▶ Spatial IR (versioned/typed/validated)
 OpenUSD USDA   ──┤        │
 measured data  ──┘        ├─▶ CoreProgram (internal ODE/force/event engine)
 equations/discovery ──────┤        └─▶ Consistency monitor / invariants
                            ├─▶ RapierBackend (3D rigid-body/contact/joint backend)
                            ├─▶ Reference/comparison backends (MuJoCo, SciPy, PySINDy)
                            └─▶ Agent API ──▶ Graph IR symbolic bridge
```
- **Internal core (`spatial-ir`)**: dependency-minimal (`serde`, `serde_json`), validates schema/units/geometry/provenance, integrates scalar ODE/particle force mechanisms, handles events/algebraic/discrete updates, agent API, memory. No rendering, no LLM.
- **Rapier backend (`spatial-ir-rapier`)**: optional crate; owns rigid-body translational/rotational state, contacts, joints, impulses. Spatial IR owns entity/geometry/material definitions, actions, mechanism declarations, validation. Double gravity rejected by validation; friction/restitution/mass/inertia/velocities must be explicitly known (unknown → explicit refusal, no invented defaults).
- **Bridge (`spatial-ir-bridge`)**: path-depends on the unchanged SafeDecisions crate (`Program::compile`, `ReferenceExecutor`) for symbolic workflow state around physical events; no second planning architecture.

## Separation principles implemented
- **Knowledge vs state:** mechanisms/validation/evidence live in `mechanisms[]` and `memory.rs`; current state lives in `SimState`/Rapier `PhysicsWorld`/`WorldStateStore`. A gravity mechanism never stores an object's current velocity.
- **Unknown means unknown:** `Quantity.value=None` with provenance `Unknown`; validation rejects values with `Unknown` provenance; missing information report enumerates unknowns; Rapier compile refuses unknown required dynamics parameters; conditional scenarios require explicit `provenance: conditional` values (demo: `bridge_lake_person.json` unknown vs `bridge_lake_person_scenario_A.json`).
- **Incremental construction:** each mechanism is dimensionally type-checked, has applicability/limitations/validation scope/evidence/version; discovery expands hypothesis space only when validation residual exceeds a predeclared floor and uses counterexample/validation trajectories.
- **Independent verification:** internal invariants are labelled `numerical_candidate` / `model_or_numerical`; independent analytic/SciPy/MuJoCo/observation channels are kept separate in reports; docs explicitly warn self-consistency is not truth.
- **Minimal runtime deps / no mandatory LLM/GPU/render:** Python tools are offline optional; zero runtime model calls; all benchmarks CPU headless.

## Execution data flow (agent)
`load_world` → validate/compile → initialize state (unknown initial state refuses unless explicit overrides) → `observe()` returns only declared `observable` observation schemas (noise deterministic) while `privileged_state()` is separate → typed `step(actions, dt)` → events/constraints/reward/termination → `snapshot/restore/fork/simulate/batch_simulate` → `get_uncertainty/explain_transition`. Physical time, substeps and limits are explicit (`dt>1s` rejected; `max_steps` budget).
