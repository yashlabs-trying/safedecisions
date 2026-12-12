# Simulation Ablation

## Status: NOT COMPLETED / UNTESTED

The required three-way experiment (direct planning, real-state snapshot, simulation-
driven exploration) was not implemented on the new real environments.

What exists:

* Phase 5/6 assignment comparison: snapshot BFS 0/33 within 30 nodes; product/CP-SAT
  solved all. That is an assignment ablation, not a real engineering simulation test.
* Real FS/deployment/cross tasks were executed from planner output, but no equivalent
  real-state snapshot search was built for them.

Therefore no claim is made that simulation reduces real exploratory operations on
filesystem, deployment, or cross-system tasks.
