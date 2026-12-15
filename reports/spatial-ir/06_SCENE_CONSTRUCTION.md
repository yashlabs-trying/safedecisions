# Scene Construction

## Input modalities actually supported
1. **Structured JSON / typed descriptions** directly as Spatial IR (`World::from_json` + validation + missing-information report).
2. **Restricted Scenic-like declarative subset** (`scene.rs::import_scenic_subset`): `scene`, `units`, `seed`, `param`, `new Sphere/Box/Cylinder/Capsule/Point ...`, properties `radius`, `half_extents`, `position (x,y,z) [m|cm|mm|km]`, `position in BoxRegion(...)/SphereRegion(...)`, `position in sample BoxRegion(...)`, `mass value unit|unknown`, `velocity`, `friction`, `restitution`, `orientation (w,x,y,z)`, `require A above|below|inside|outside|near|far|on top of|attached to|intersecting|facing|between B [clearance|distance value unit]`.
3. **OpenUSD ASCII subset importer** (`scene.rs::import_usda`, dependency-free): stage metadata `defaultPrim/upAxis/metersPerUnit/kilogramsPerUnit`; `Xform/Scope` frames; `Cube/Sphere/Cylinder/Capsule/Mesh(triangles)` geometry; `UsdPhysicsRigidBodyAPI`/`CollisionAPI`/`MassAPI` via apiSchemas or attributes; `physics:mass`, `physics:centerOfMass`, `physics:diagonalInertia`, `physics:rigidBodyEnabled`, `physics:kinematicEnabled`, `physics:collisionEnabled`, `physics:staticFriction/dynamicFriction/restitution`; `Material` prim + `material:binding` relationship; nested transform hierarchy; explicit reporting of unsupported prim types/apiSchemas (e.g. `PhysicsRevoluteJoint` reported, not ignored) and xformOp limitations.
4. Mathematical equations → compiled into mechanism JSON (discovery module).
5. Measured state trajectories → equation discovery input (`TrajectoryData` arrays).
6. Structured sensor observations → observation schema values / trajectory datasets; not yet an import to full 3D witness scene.

**Explicitly unsupported:** arbitrary natural language, photographs/video, free-form Scenic Python programs, arbitrary USD composition/instancing/joints, mesh vertex normals/UVs/textures. No image understanding is claimed and no vision model is invoked.

## Relationships → explicit geometric constraints
| Relation | Explicit geometric predicate (examples) |
|---|---|
| above/below | support half-extent along up axis; `(a_bottom - b_top) >= clearance`; below symmetric |
| on_top_of | vertical surface gap within contact tolerance (and not deeply penetrating) plus horizontal overlap margin |
| inside/outside | containment margin using container geometry (sphere/box/cylinder/compound bounding children) minus subject bounding radius |
| near/far | center distance vs threshold |
| attached_to | surface gap ≤ clearance/tolerance |
| intersecting | bounding overlap ≥ -tolerance (bounding sphere/compound approximation for curved shapes) |
| facing | orientation local +X (or supplied direction) dot direction-to-target ≥ cosine threshold |
| between | collinearity path excess `|ab|+|bc|-|ac|` ≤ tolerance |
Relations preserve `mode` (`exact`/`region`/`sampled`/`constraint`), provenance and evidence. All 11 are verified in `representation_check_results.json`.

## Preserving exact vs allowed vs sampled
- Exact declared positions get provenance `modeled` with note `exact declared position`.
- Allowed regions produce an `allowed_region` evidence reference and leave exact position unknown/unfixed (unless also sampled).
- Sampled positions are generated deterministically from seed, marked `provenance: conditional` with note **"sampled from allowed region; NOT a verified observation"**, and reported under `sampled_quantities`. Same seed reproduces identical sample; different seed changes it (verified).
- Unknown mass remains `value:null, provenance:unknown` and appears in `unknown_quantities` and `missing_information`.

## Qualification results (`raw/scene_import_results.json`, `evidence/scene_import_results.json`)
- **OpenUSD native-authored sample:** 15/15 checks: 3 entities; Z up preserved; rigid body/static kinds; mass 1.5 kg; inertia diag 0.03; translation 2.0 m; material-bound friction 0.6 and restitution 0.2; ground collision; cube size 0.5→half extents 0.25; Xform hierarchy parent preserved; Platform frame translation [2,0,0.5], quaternion 90° about X, scale 1.5 preserved; imported provenance; explicit missing info for unbound ground friction; no unsupported schemas.
- **Scaled USD:** 3/3 (metersPerUnit=0.01, kilogramsPerUnit=0.001, upAxis Y): radius 50→0.5 m, translation 100→1.0 m, mass 2000→2.0 kg, Y preserved.
- **Unsupported schema reporting:** `def PhysicsRevoluteJoint` reported in `unsupported_schemas` (`reported: true`).
- **Scenic subset:** 8/8: exact quantities reported; allowed region reported; sampled distinguished from observation; seed reproducibility; seed changes sample; unknown mass preserved; 5 relations translated to constraints; imported world validates cleanly.
- **Native Scenic execution:** not executed; limitation recorded in manifest and verdict.
- **Feature fidelity:** 100% of documented supported properties preserved across all checks (26/26); this is a scoped fidelity claim, not full format coverage.

## Outputs of automatic construction
`World` + `SceneImportReport` includes executable partial model, missing-information list, unknown quantities, allowed regions/samples, unsupported schema list, provenance/upstream commit, validation scope, and mechanism limitations (used as candidate questions/experiments). No hallucinated defaults: Rapier compile refuses missing required values; scenario assumptions require explicit conditional provenance.
