# Mathematical Object Representation

## Entities and properties
Entities are typed records, not mandatory rigid bodies. Supported `kind`: `rigid_body`, `static`, `kinematic`, `region`, `field`, `frame`, `abstract`. Applicable properties are stored only when relevant: stable id, entity_type, parent frame, local transform (translation, scalar-first quaternion, scale), geometry, mass (kg), center of mass, inertia tensor (kg·m²), material (density, friction, restitution, optional thermal conductivity/specific heat), collision settings, initial velocities (m/s, rad/s), external force (N), internal state, connections, evidence/uncertainty/provenance.

## Geometry primitives
`point`, `line(length)`, `plane(normal, offset)`, `sphere(radius)`, `box(half_extents)`, `capsule(radius, half_height)` (axis local Z), `cylinder(radius, half_height)` (axis local Z; Rapier backend rotates Y→Z internally), `convex(points)` (≥4 non-coplanar points), `mesh(points, triangles)` (USDA triangle meshes; trimesh collider in Rapier), `compound(children with transforms)`. Validation rejects non-finite values, non-positive dimensions, degenerate convex sets, empty compounds, invalid mesh indices. Volume/bounding-radius helpers exist; mesh volume is reported as zero (not approximated).

## Mathematical validation (P0)
- **Finite values:** all numeric fields checked; NaN/Inf rejected at parse/validation/evaluation/runtime.
- **Rotations:** quaternions scalar-first `(w,x,y,z)`; norm must be within 1e-3 of 1; transforms support translate/rotate/scale composition with inverse; right-handed default; hierarchy resolved with cycle detection.
- **Mass:** if present and known must be >0 kg; unit dimension must be M; absent/unknown remains unknown; rigid-body dynamics require explicit known mass.
- **Inertia tensor:** symmetric, finite, positive-definite; Jacobi eigen-decomposition checks principal moments satisfy the triangle inequality (`I1+I2 >= I3` within tolerance); unit must have dimension M·L²; scale converted to SI. Inertia absent remains unknown (Rapier dynamic bodies refuse rather than invent).
- **Friction/restitution/density:** friction ≥0; restitution in [0,1]; density >0; unknown fields remain `None` and are reported by `missing_information`.
- **Provenance:** known values require non-`unknown` provenance; `unknown` value may not carry observed/modeled provenance; conditional scenario values must be tagged `conditional` (bridge-lake demo does this).

## Unknown handling
`missing_information(world)` enumerates absent/unknown masses, geometry, inertia, friction/restitution, initial velocities, scalar/control/parameter values, unknown constraint distances, mechanism unknowns and limitations. Example bridge-lake base world reports 8 missing properties and Rapier initialization returns `UnknownState("entity person: mass unknown")` rather than simulating invented values. Scenario A supplies explicit conditional values and runs.

## Representation qualification
`raw/representation_check_results.json`: **27/27** checks passed: deg↔rad and cm↔m conversions, force dimension `N == kg*m/s^2`, mass vs weight distinct, velocity+mass rejected, `sin(velocity)` rejected, NaN rejected, unnormalized quaternion rejected, impossible inertia rejected, negative geometry rejected, frame hierarchy rotation+translation composition, frame cycle rejected, all 11 spatial relations evaluated correctly, unknown mass not invented, unknown state refused by engine, certificate binding/staleness detected, mechanism dimensional rejection. Target/actual relation semantics are geometrically explicit (e.g. surface gaps with support half-extents along up axis, containment margin with shape dimensions, collinearity excess for `between`, cosine threshold for `facing`); some relationships use bounding-sphere approximations for curved/compound shapes and are documented as such in code.
