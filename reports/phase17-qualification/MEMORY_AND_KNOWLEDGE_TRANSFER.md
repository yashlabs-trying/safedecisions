# Memory and Knowledge Accumulation

## Architecture inspection

- **Persistent current world state:** per-run EvidenceStore and model exist, but no service-level persistent world state across sessions.
- **Permanent validated adapter memory:** absent from automatic pipeline. `RuleLibrary`/`Mechanism`/`validate_transfer` are standalone modules; `discover_environment` never reads or writes a library, has no memory parameter/API, and no promotion/invalidation of persistent knowledge.
- **Adaptive memory for unfamiliar mechanisms:** absent; every call starts with an empty EvidenceStore and new discovery (fixture cache in `experimental/phase17/run_qualification.py` is evaluation-only).
- **Mechanism reuse/promotion:** not automatic; original transfer tests manually extract/instantiate/validate synthetic mechanisms.
- **Invalidation persistence:** `EvidenceStore.invalidate_rule` and `DriftMonitor` operate within a run; no durable store across runs.

## Curriculum experiment (30 V2 familiar/composition environments, budget 120)

- First 15 mean actions **113.9**, success 8/15; last 15 mean actions **117.1**, success 5/15; improvement ratio **0.973×** (no improvement).
- Repeated discovery of the same 5 environments twice gave identical action counts (`same_actions` all true) and similar wall times; no in-process learning/cache. Memory growth is only per-run evidence discarded after call.
- Transfer module standalone: original 5/5 positive synthetic activation transfer median 10.5× observation reduction and 15/15 negative rejection reproduced; our V2 composition hidden-shared cases fail 0/2 and cascade 0/2, and transfer is not invoked by the automatic constructor, so no cold-vs-warm system improvement exists.
- Negative transfer: original test 15/15 rejected; however because transfer is not in discovery path, the system cannot automatically reject transferred knowledge during construction; this is a missing integration requirement.

## Answer

Knowledge accumulation/transfer **is not demonstrated** and is a major gap for API V1 ("Automatic knowledge accumulation: Demonstrated" = FAIL). Required next work: persistent versioned adapter store, mechanism-level generalization/entity mapping, promotion gate with independent falsification, dependency-aware invalidation and cold/warm teaching experiments.
