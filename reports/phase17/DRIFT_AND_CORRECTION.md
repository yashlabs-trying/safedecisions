# Component K — Drift Detection, Correction and Rollback

## Loop implemented

`Predict -> Execute -> Independently Observe -> Compare -> Classify contradiction -> Invalidate affected rule -> Investigate/probe -> Repair -> Revalidate`

Implemented in `phase17/drift.py`:
- Classification: state drift, structural drift (action set changes), behavioral drift
  (acceptance/effect contradiction), semantic drift (boolean/numeric actuator polarity
  inversion), initial assumption mismatch, action-rule error.
- Earliest divergence, affected rule ids, rule versioning and model rollback.
- Evidence generated during validation/drift is immutable and provenance-linked.
- Repair uses observations from the first detected contradiction onward for changed rules
  (old-version evidence is excluded for that rule), preserving unaffected rules.

## Measured results

- Hidden polarity after observable change: 20/20 detected; latency 1 action; false alarms 0.
- Injected hidden-mechanism variations: 20/20; stale acceptances after detection 0; control false alarms 0/6.
- Activation mechanism changes (toggle/conditional/dependency) after deployment: 6/6 detected, 6/6 repaired models completed held-out trajectories, 6/6 unaffected-rule preservation; 1–2 revalidation rounds.
- Filesystem omitted-precondition scenario: detected at step 3; affected rule repaired; remaining 97/97 steps exact.

## Limitations

- Detection requires informative observations: unexercised hidden mechanisms cannot be detected (consistent with research findings). Rare delayed defect required 17 probes at budget 100 and was missed at budget 10.
- Non-stationary environment changes are handled as versioned rule revisions, not one static model; stale evidence for the affected rule is excluded, but evidence storage is not yet a persistent lineage database.
- Rollback of simulation state and rule versions is implemented; no claim of environment rollback or neural weight reversal.
