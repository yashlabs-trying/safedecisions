# Spatial IR Specification (version 0.1.0)

Schema artifact: `spatial-ir/schemas/spatial-ir-0.1.schema.json`. Rust types: `spatial-ir/crates/spatial-ir/src/model.rs`. Loader rejects unknown `ir_version` prefixes other than `0.1`, invalid units, duplicate ids, non-finite numbers, unnormalized quaternions, non-positive masses/geometry, inadmissible inertia tensors, dimension/type errors, invalid provenance combinations, stale certificates, and backend/mechanism ownership conflicts.

## Top-level world
| Field | Meaning |
|---|---|
| `ir_version` | `0.1.0` (versioned schema) |
| `name`, `description` | identity / provenance notes |
| `units` | SI unit strings + `up_axis` (`Z`/`Y`) + `handedness` (`right`/`left`) |
| `backend` | `kind` (`internal`/`rapier`/`mujoco`/`reference`), gravity, `owns_gravity`, precision, method, `dt`, `substeps`, solver iterations, max steps, seed |
| `frames` | named coordinate frames with parent, translation, scalar-first quaternion `(w,x,y,z)`, scale, cycle-checked hierarchy |
| `entities` | E: id, entity_type, kind (`rigid_body`, `static`, `kinematic`, `region`, `field`, `frame`, `abstract`), parent/transform, geometry, mass, COM, inertia, material, collision, velocities, force, connections, internal_state, evidence/uncertainty/provenance |
| `state` | S: continuous `scalars` (name, unit, initial, provenance, uncertainty, bounds) and `discrete` (bool/int/text initial) |
| `controls` | typed input channels (name, value, unit, min/max, provenance) |
| `parameters` | world quantities with value, unit, provenance, uncertainty, bounds, source |
| `mechanisms` | M: executable knowledge (ODE/force/algebraic/discrete_update/event/gravity) with version, inputs/outputs/bindings, equations, guard/effects, methods, applicability, evidence, limitations, validation_scope, certificate, provenance |
| `actions` | A: typed action catalogue (`set_scalar`, `set_control`, `set_discrete`, `apply_impulse`, `set_velocity`, `set_force`, `noop`) with target/component/unit/bounds/at_local |
| `joints` | fixed/revolute/spherical/prismatic joints with anchors, axis, limits, motor spec, contacts flag |
| `constraints` | joint distance, nonpenetration, custom boolean expression, relationship constraints |
| `invariants` | energy/momentum/mass/custom with expression, dissipation power, external power, isolated flag, tolerances, assumptions |
| `relationships` | explicit geometric relations (`above`, `below`, `inside`, `outside`, `near`, `far`, `on_top_of`, `attached_to`, `intersecting`, `facing`, `between`) with mode `exact|region|sampled|constraint`, clearance/threshold/tolerance, provenance, evidence |
| `observations` | O: explicit observation schema (kind/target/property/unit/noise/latency/observable) consumed by agents |
| `uncertainty` | U: epistemic/aleatoric/interval entries plus per-quantity `uncertainty` metadata |
| `validation_scope` | validated_against, parameter ranges, horizon, methods, assumptions, limitations, evidence ids, optional certificate |
| `reward`, `termination` | optional typed expressions for agent interface |
| `memory_refs` | links to mechanism memory records |

## Expressions
Restricted typed expression grammar (not generated code): literals, `const(value,"unit")`, variables, vector/scalar ops, comparisons/boolean ops, `if(cond,a,b)`, functions `sin,cos,tan,exp,log,sqrt,abs,norm,length,dot,cross,vec,min,max,clamp`, integer powers `^n`. Type checker tracks scalar/vec3/bool and SI dimensions; e.g. `v + m` (velocity + mass) is rejected (`expression_error`/`dimension_mismatch`). `e` is not reserved (Euler constant available as `exp(1)`; `pi` reserved).

## Mechanisms by kind
- **oid/ode** (`kind: ode`): `derivatives: {target: expr}`; derivative target must be a world scalar or bound scalar; units must equal state unit / s. Combined derivative contributions are integrated by one world integrator method (no double integrators).
- **force/gravity**: target entity + vec3 force expression (N); `backend_owned` marks backend-owned mechanisms; validation rejects double gravity.
- **algebraic**: equations assign scalar state each step; **discrete_update**: bool/int/scalar equations evaluated each step by priority/id.
- **event**: boolean guard with expression effects (`assign`/`add`); guard margin extraction supports comparisons, `&&` (max margin), `||` (min margin), `!`; crossing from false→true triggers effects; root found by bisection (48 iterations) and re-integrated after effect.
- Every mechanism carries `limitations` (validated; empty limitations yields a warning), applicability, version, provenance, evidence, and optional stale-checked certificate (FNV-1a canonical fingerprint excluding certificate itself).

## Unsupported / explicitly rejected
No PDEs, DAE solver, FMI/Modelica translation, stochastic mechanisms, multi-axis relational fluents, dynamic indexing, mesh collision in core, arbitrary natural-language scene input, or hidden LLM calls. Rapier backend rejects scalar ODE/algebraic/event mechanisms rather than silently ignoring them; core rejects unknown initial states/controls/parameters required by active mechanisms.
