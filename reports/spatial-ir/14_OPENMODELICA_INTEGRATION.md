# OpenModelica Integration

## Repository audit
Pinned head `79be815d6b4897ef24790fdd80be09345dcb0a2e` (OSMC-PL license). Root repository layout inspected via GitHub API: `OMCompiler` (compiler frontend/backends/runtime), `OMSimulator` (FMI/SSP co-simulation), `OMEdit`, `OMParser`, `OMNotebook`, `OMShell`. Modelica is declarative acausal equation modeling with components/connectors, algebraic/differential/DAE equations, events, initialization, solver selection, and FMI export.

## Execution status — explicitly not performed
- `which omc` absent on the available macOS arm64 machine; OpenModelica native installation impractical within budget (large C++/C/Fortran/Java build). No native OpenModelica model was compiled or simulated. This is a documented qualification limitation, not a claim of functionality.
- No arbitrary Modelica→Spatial IR translator was attempted (explicitly out of scope per mission). No FMI binary execution/isolation was implemented or tested.

## Locally implemented equation-inspired mechanisms
`examples/mechanisms/mechanism_library.json` defines parameterized reusable templates: gravity, constant acceleration, spring+damping, damper, quadratic drag, Coulomb friction template, oscillation, Newton cooling, linear two-compartment energy/resource transfer. These compile to Spatial IR mechanisms with units, parameters, applicability, limitations, validation scope and evidence, and are exercised in core/Rapier scenarios. This is our own implementation inspired by equation-based composability, **not** OpenModelica output.

## Integration design if retained
Use OpenModelica only as an offline compiler/reference backend for suitable DAE/event systems; export FMI/CSV trajectories for independent comparison; isolate and sandbox compiled external binaries as untrusted code; never translate arbitrary Modelica into the restricted expression runtime. For production runtime, prefer internal equation library + SciPy/Rapier references. Current recommendation: retain OpenModelica as optional offline reference only after actual installation/testing; no production dependency.
