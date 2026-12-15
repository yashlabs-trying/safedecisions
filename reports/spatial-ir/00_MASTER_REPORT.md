# Spatial IR — Master Report

**Branch / worktree:** `research/spatial-ir-mathematical-world-engine` at `/Users/harshvardhansinghshekhawat/spatial-ir-research` (isolated git worktree from SafeDecisions commit `c80d505`). All spatial engine code is new under `spatial-ir/`; production Graph IR/Rust core in `src/` was **not modified**. Commits were made locally only; nothing was pushed.

## Integrity and inspected prior work
- `git cat-file -t 5704101` and `git cat-file -t d0c3713` verified; `git fsck --connectivity-only` produced no errors.
- Inspected without modification: Phase 19 root-cause audit `5704101` (missing predictive state / expressiveness / verification circularity findings), Phase 20 adversarial results `d0c3713` (aggressive falsification, selective verification tradeoffs), Graph IR specification `reports/GRAPH_IR_SPECIFICATION.md`, and Rust state/transition/snapshot systems in `src/`.
- Phase 21 worktree contains uncommitted experimental `phase21/{engine,hypotheses,worlds}.py` and raw evidence only (no final report). Its files were read-only inspected; we reused the high-level lesson (latent predictive state must be separate from parameter estimation) and implemented an independent, qualified hidden-state module.

## What was built
| Component | Location | State |
|---|---|---|
| Spatial IR typed schema, units/dimensional analysis, geometry/frames, expressions, validation | `spatial-ir/crates/spatial-ir` | implemented, unit tests 11/11 |
| Core ODE/force engine (RK4, symplectic Euler, velocity Verlet, events with bisection, algebraic/discrete updates, invariants) | same | implemented, 20/20 core scenarios |
| Rapier 3D backend (bodies, colliders, mass/inertia, joints/motors, force mechanisms, actions, bincode snapshots with revision fingerprint) | `spatial-ir/crates/spatial-ir-rapier` | implemented, 19/19 scenarios, 10,000 branches |
| Scene importers (structured JSON, dependency-free USDA subset, restricted Scenic-like subset) | `spatial-ir/crates/spatial-ir/src/scene.rs` | 26/26 import checks |
| Offline equation discovery (local STLSQ + weak form + bounded hypothesis expansion) | `spatial-ir/python/spatial_ir_lab/discovery.py` | 27/27 representable synthetic environments at budget 1000 |
| Hidden-state analysis | `spatial-ir/python/spatial_ir_lab/hidden_state.py` | partial recovery, honest failures |
| Consistency monitor, hallucination stress injection | core + `hallucination_stress.py` | 8/15 internal detection; 7 internally undetectable errors documented |
| Two-memory store (permanent/adaptive/world state) | `spatial-ir/crates/spatial-ir/src/memory.rs` | 4/4 memory tests |
| Agent/RL headless API and demo world | `agent.rs`, `examples/worlds/bridge_lake_person*.json` | 6/6 regime-task cells success (5 episodes each) |
| Physical-symbolic bridge to Graph IR | `spatial-ir/crates/spatial-ir-bridge` | bidirectional demo passes |
| Reports/raw/evidence/traces | `reports/spatial-ir/` | this deliverable |

## Qualification headline (all synthetic unless stated)
- **Physics reference suite:** **68/68** deterministic scenarios passed within predeclared tolerances: 20/20 internal core (analytic/SciPy references), 19/19 Rapier (including collisions, friction, incline, stacking, joints, articulated, force mechanisms, actions), 27/27 representation/spatial-relation checks, 2/2 cross-engine comparisons (Rapier vs MuJoCo 4.1.0). Total suite wall time 0.53 s (CPU, headless).
- **Scene import:** 15/15 OpenUSD checks on a native `usd-core` authored stage, 3/3 unit-scale checks, 8/8 restricted Scenic-subset checks; unsupported schemas are explicitly reported. Native Scenic execution was **not** run (heavy dependency chain); native OpenModelica was **not** run (`omc` unavailable on macOS arm64).
- **Equation discovery:** sealed pre-run manifest `raw/discovery_freeze_manifest.json` (hashes matched at run). At budget 1000 samples: **27/36 discovered within tolerance + 6 correct refusals + 3 unexpected-but-accurate models** = all 27 representable environments solved, 0 false refusals, 0 silent wrong models. All 13/13 representable held-out environments solved. Lower budgets (10–50) are poor (0–1/36 success, many false refusals): roughly ≥100 samples (≈3 independent trajectories) is required here.
- **Hidden state:** observable-state conflict detector flagged latent-force and hidden-velocity cases; finite-difference state augmentation recovered hidden velocity (1.37% position error); constant hidden mass parameter recovered to 3.8e-6 relative error (parameter estimation, not latent state); a linear latent mode was detected for the latent-force environment but its physical parameters were **not** correctly identified; actuator mode and temperature-friction state were not solved.
- **Long horizon (open-loop, no resync):** 4/4 exact supplied worlds and 3/3 learned worlds completed all horizons through **10,000 decision steps** (500 s physical, dt=0.05 s, 5 internal substeps at 0.01 s). A delayed-spring model falsely accepted at 5 s diverged at decision step 6 and reached ~1e126 error; a parameter-change world first diverged at step 213 (10.65 s after switching k at 10 s); hidden latent state was correctly refused (0 coverage, 0 trusted silent wrong).
- **Consistency / hallucination:** 15 injected defect cases; 8 detected internally (4 validation/dimensional/geometric/stale certificate, 3 invariant/extrapolation, 1 execution refusal); 10 detected with independent observations; **7 physically wrong cases remained internally consistent** (wrong consistent mass, wrong initial velocity, accounted hidden force, wrong Rapier friction, missing object without relationship, wrong collision geometry, wrong learned coefficient without invariant).
- **Snapshots/branching:** core and Rapier 10/100/1000/10,000 branches; Rapier snapshot ~1.5 µs and 3,284 bytes per branch at 10k in release; deterministic byte-exact replay after collisions/joints/actions; zero contamination; snapshots from a different world revision are rejected. Snapshots after core event verified.
- **Performance (CPU-only, release):** core ODE ~0.45–0.59M steps/s; native headless Rapier bounce ~4.89M steps/s vs Spatial IR Rapier same scene ~1.81M steps/s (~2.7× overhead); MuJoCo Python pendulum ~0.98M steps/s vs Spatial IR Rapier pendulum ~0.47M steps/s (different model/solver and Python loop overhead; not an equivalent-fidelity claim). Validation monitor overhead 0.17–0.23× simulation time. Snapshot branching is cheap (core ~0.1–0.2 µs, Rapier ~1.5 µs per snapshot).
- **Agents:** reach-target and stabilize-inverted-pendulum, 5/5 episodes per observation regime (privileged state, realistic noisy observations, partial observations with finite-difference velocity); 0 false completions, 0 incorrect admitted experiences. Tasks are easy enough that partial observations also succeed; this is not evidence of general partial-observability robustness.
- **Symbolic bridge:** Graph IR rejects premature delivery; authorization + start_task trigger Spatial IR push force; observed payload crossing x≥3 m triggers Graph IR `mark_delivered`; symbolic delivered state stops force. Goal reached at t=1.6 s, final x=3.197 m.

## Central research question
*Can accurate executable mathematical representations of unfamiliar physical environments be constructed from limited information and simulated without LLM/rendering?* **Conditional yes within a narrow scope:** for synthetic 2nd-order ODE families representable by a documented generic feature library (with bounded expansion), yes with ~100–1000 samples; common rigid-body/contact/joint scenes compile to Rapier and agree with analytic/MuJoCo references; scene import preserves supported physical metadata. It is **not** solved for general hidden latent dynamics, delayed/partially observed systems, arbitrary nonlinearities outside the feature hierarchy, real-world perception, fluids/deformables, or certified real-world safety. Internal consistency alone cannot detect physically wrong but self-consistent models.

## Top limitations / missing research
1. Automatic latent-variable induction and identifiability under partial observation remains the largest gap.
2. Feature-library expansion is bounded and heuristic (ranked by validation residual); outside-library mechanisms can be mislabeled or refused.
3. Validation split leakage/coverage: low-budget wrong models can fit validation; need independent counterexample/active experiments.
4. Physics backend coverage is split: core has no rotations/contacts; Rapier has no scalar ODE/events; MuJoCo is reference only; OpenModelica/FMI untested.
5. Real-world grounding/perception (images/video) and independent real measurements are absent; all benchmarks are synthetic.
6. Documentation/benchmark scale is prototype-level; some error channels are coarse (e.g., Rapier contact penetration monitor, FMI isolation).

See `24_FINAL_VERDICT.md` for the required 20 answers and per-capability GO/CONDITIONAL GO/NO GO verdicts.
