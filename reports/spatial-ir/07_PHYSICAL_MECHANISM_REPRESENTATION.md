# Physical Mechanism Representation

## Typed executable mechanisms
Each `Mechanism` record contains: `id`, `version`, `family`, `kind` (`ode`, `force`, `gravity`, `algebraic`, `discrete_update`, `event`), optional `target` entity, typed `inputs`/`outputs` (`scalar`/`vec3`/`bool` + unit), local parameter quantities with units/bounds/provenance, `bindings` mapping local names to world state/control/parameter/entity builtins (`pos, vel, mass, gravity, dt, time`), `derivatives` / `force` / `expression` / `equations` / `guard` / `effects`, priority, supported numerical methods, applicability condition/scope/assumptions, evidence, limitations, validation scope (validated_against, ranges, horizon, methods, assumptions, limitations, evidence ids, certificate), uncertainty, enabled, backend_owned, provenance.

Expressions are a restricted validated AST (no arbitrary generated-code execution). Discovery compiles learned equations into parameterized expressions with dimensionally derived coefficient units (examples in `raw/discovered_equations/`).

## Supported mechanism families
Initial internal library (`examples/mechanisms/mechanism_library.json`):
- Gravity / constant acceleration (ODE)
- Springs (Hooke), damping, oscillations
- Friction (Coulomb template), linear and quadratic drag
- Simple Newton cooling / two-body thermal exchange
- Resource/energy transfer between compartments (with loss)
- Parameterized reusable bindings; discovery compiles arbitrary discovered ODE mechanisms in the same representation.

## Execution semantics
- **CoreProgram** builds a unified derivative vector from core scalar state plus core dynamic rigid-body particle state; ODE contributions to same variable are additive; one world-selected integrator owns all state variables (no multiple integrators per variable). Methods: `rk4` (default), `semi_implicit` (symplectic Euler for detected `x'=v, v'=f` pairs and particle forces), `verlet` (velocity Verlet, predictor for velocity-dependent forces); `semi_implicit`/`verlet` reject unpaired scalar state variables explicitly. `analytic`/`backend` are not valid internal methods.
- **Force mechanisms**: evaluated each step in target entity environment; unknown reference → `UnknownState`; external force/extra action force added; acceleration = force/mass.
- **Algebraic / discrete updates**: sorted by (priority, id) and applied each substep/step; equations typed; text discrete updates return explicit unsupported in typed assignment contexts.
- **Event mechanisms**: guard margin extraction (`<,<=,>,>=`, `&&`=max, `||`=min, `!`=negation); rising-edge trigger on margin crossing from >0 to ≤0; bisection 48 iterations integrates from previous state to root; effects evaluated in root state and applied before continuing remainder; event ordering by earliest root time, then priority/id; max 32 event iterations per substep (explicit error). `core_event_bounce` event timing matched analytic to 4e-16 relative error after parser fix (not reserving parameter name `e`).
- **Ownership / no double physics**: validation rejects a non-backend-owned gravity mechanism when backend `owns_gravity=true`; Rapier backend rejects ODE/algebraic/event mechanisms instead of ignoring them; core backend rejects unknown scalar initial states/parameters/controls needed for prediction.

## Applicability, evidence, uncertainty, versioning
Validation checks applicability expression type, unit consistency, target existence, method compatibility, duplicate ids, evidence ids non-empty, limitations presence (warning if absent), and certificate staleness (fingerprint excludes certificate itself; content mutation/version change → `stale_certificate` error). Learned mechanisms in compiled worlds carry provenance `learned`, evidence ids, applicability scope, known limitations and validation scope; promotion into permanent memory `memory.rs` requires a matching certificate with non-empty evidence, validated_against and limitations.

## Known limitations
No general DAE/Modelica translation, no FMI, no stochastic mechanisms/PDE/fields, no algebraic loop iteration (algebraic/discrete equations are direct assignments), event bursts can hit explicit 32-iteration budget, expression evaluator is tree-walked (slower than generated code; safety tradeoff), core backend has no rigid-body rotation/contact, and Rapier backend does not execute scalar ODEs or event mechanisms.
