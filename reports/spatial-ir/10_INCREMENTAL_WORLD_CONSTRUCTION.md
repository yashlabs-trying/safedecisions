# Incremental World Construction

## Protocol implemented
Construct small mechanisms and validate before adding/expanding:
1. Identify available evidence (typed scene/observations/measurements; provenance/uncertainty).
2. Build minimal candidate representation in Spatial IR (entities/state/mechanisms/actions/observations).
3. Static checks: dimensions, units, finite values, admissible inertia/geometry/rotation, provenance (P0 gate, never skipped).
4. Independent evidence check: analytic reference, SciPy/MuJoCo/Rapier cross-reference or held-out trajectories.
5. Attempt falsification only on unresolved mechanisms/dependencies: discovery expansion candidates compared on validation trajectories; consistency monitor checks declared invariants/constraints; hallucination stress injection evaluates detection channels.
6. Search for hidden state when residual/conflict persists (state augmentation, latent linear candidate, refusal when unidentifiable).
7. Challenge relationships/mechanisms against other mechanisms (double-gravity/unit mismatch/ownership conflicts, stale certificate rejection, unknown referenced entities).
8. Add validated knowledge to partial world; report missing info, uncertainties, candidate experiments, supported scope.
9. Re-evaluate affected mechanisms when parameters/versions change; mark old versions deprecated/challenged in memory.
10. Expand scope only when justified by evidence.

## Connection to prior phases
Phase 20 showed aggressive falsification of unresolved rules improved coverage vs baseline; indiscriminate whole-world stress testing increased cost without consistent gains. We therefore implemented **selective** checks: expansion only when validation residual > predeclared floor (8/36 envs expanded at B=1000; false refusals fixed for 4/5 expansion targets), consistency checks using only declared invariants/assumptions (energy balance accounts dissipation/external work), and stress injection as diagnostic rather than runtime blanket rejection. Phase 19 audit's circular-verification failure motivated certificate binding (fingerprint excludes certificate, stale version/fingerprint detection, memory promotion requires evidence). Phase 21 uncommitted latent work motivated keeping latent module separate and reporting parameter-identifiability failures.

## Evidence of incremental behavior
- Scene importer reports unsupported schemas instead of dropping (e.g. PhysicsRevoluteJoint).
- Missing properties remain unknown; conditional bridge-lake scenario A explicitly separates assumptions from facts.
- Discovery at B=1000 refuses 6 unsupported/hidden/delayed worlds, discovers 27 representable, reports 3 within-tolerance proxies as unexpected accurate rather than claiming structural truth.
- Long-horizon delayed-spring model falsely accepted at 5 s diverges at step 6; monitor extrapolation/validation scope mechanism can flag horizon/range exceedance if declared; active validation requirement would reject it on longer independent data.
- Memory challenges mechanism after counterexample and removes it from automatic reuse.

## Limitations
Incremental construction is still human-orchestrated; automatic experiment design is demonstrated only on hidden-mass candidate selection; validation coverage depends on chosen trajectories; no automated re-synthesis loop integrated end-to-end with a real environment; synthetic-only evidence.
