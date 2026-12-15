# Snapshot, Branching and Reproducibility

## Snapshots
- **Core** (`Snapshot` in `agent.rs`): complete `SimState` (time, continuous scalar state, discrete state, controls, entity positions/velocities/extra forces, RNG state), snapshot time/rng, plus **world/mechanism revision fingerprint**. `restore` rejects snapshots from a different world revision (`StaleCertificate`). Snapshot JSON size ~292 bytes for event-bounce state.
- **Rapier** (`snapshot_bytes`): bincode serialization of backend `RapierState { PhysicsWorld, time, controls, discrete, extra force, rng, step_count, event_log, model_fingerprint }`. Rapier serde skips pipeline workspaces/CCD workspace by design; bodies/colliders/broad+narrow phase/islands/joints/soft bodies are included. Restore validates model fingerprint; stale revision rejected. Size 2.5–4.0 KB depending scene.
- **Qualification** (`raw/snapshot_core_qualification.json`, `raw/snapshot_rapier_qualification.json`): core snapshot before/after event (event observed between snapshots) deterministic replay after event = true; backward restore = true; parent uncontaminated = true; stale revision rejected = true. Rapier after 700 bounce collision steps, 800 pendulum joint steps, 20 impulse-action steps: deterministic replay byte-exact, repeated restore byte-exact, parent uncontaminated, stale revision rejected for all 3 scenarios.

## Branch benchmarks (release, CPU, `raw/branch_core_results.json`, `raw/branch_rapier_results.json`)
| Branches | Core snapshot µs | Core state bytes | Rapier snapshot µs | Rapier bytes/branch | Replay deterministic | Contamination observed |
|---:|---:|---:|---:|---:|---|---|
| 10 | ~0.51 (debug release? measured release run values in raw: 1.03 fork ns ratio etc) | 139 | 10.6 | 3,284 | yes | none |
| 100 | ~0.21 | 139 | 1.93 | 3,284 | yes | none |
| 1,000 | ~0.16 | 139 | 2.96 | 3,284 | yes | none |
| 10,000 | ~0.11 | 139 | 1.51 | 3,284 | yes | none |

(Exact JSON values are recorded in raw; core release snapshot ~0.1–0.2 µs, fork restore ~0.48 µs; Rapier per-branch snapshot bytes lower bound ~33 MB for 10k snapshots plus live PhysicsWorld overhead not directly measured by RSS. Core branch state JSON bytes 139 is a lower bound; shared immutable `Arc<World>`/`Arc<CoreProgram>`/`Arc<RapierModel>` avoids duplicating geometry/mechanisms. Core snapshot latencies range ~0.11–0.51 µs across branch counts.)

## Sharing vs full copies
- Immutable world/program/model behind `Arc`; each branch owns independent mutable state/backend. Core uses copy-on-write `State` style for Graph IR but Spatial IR SimState is plain owned clone (~BTreeMaps) — per-branch memory measured via JSON bytes is small for scalar worlds, not a packed array; optimization opportunity.
- Comparison: Rapier backend snapshot+bincode restore is ~1.5 µs per branch at 10k, far cheaper than recompiling world (~0.46 ms) or serializing full JSON world; full mutable backend copies are not shared (`PhysicsWorld` cannot be cloned cheaply), so snapshot/restore is the branching primitive. No mutable backend state shared between branches.
- Tested snapshot restore after collisions, joint events, control changes (impulse action), core event mechanism, and mechanism revisions (rejected stale snapshot). Delayed events not implemented as backend events in Rapier; core event case covers event restoration.

## Limitations
Rapier snapshot relies on crate serde design (some pipeline workspace skipped as intended by upstream); cross-platform bitwise determinism not claimed; memory per branch beyond serialized bytes not deeply measured; branching at 10,000 Rapier branches measured time/bytes but not peak OS RSS; RNG only deterministic state for observation noise, no stochastic physics mechanisms.
