# Track D

## Independent execution

The final run compared all 1,299 permitted transitions in 180 sequences with real Git, SQLite, file and loopback service observations. Zero mismatches. All 180 negative actions were rejected. Forcing the rejected operations in disposable fixtures still changed 36 Git workspaces. The verifier's rejection must be honored. No false SAFE or false UNSAFE was observed under these labels. raw/final/transitions.jsonl retains the projections. Fingerprints cover selected state and cannot prevent another writer from racing a check.

The engineering sample produced 45 verified successes, four bounded negatives and one unsupported task (98% classified within scope). Confirmation produced ten successes. The separate 205 historical tasks retain their original success flags. The assignment replay found zero disagreements in 10,000 cases and rejected 165 historical mutations and 165 deletions. See assignment_fidelity.json, historical.jsonl, engineering.jsonl, confirmation.jsonl and negative_controls.json under raw/final. This evidence does not certify arbitrary adapters.

## Frozen prediction, refresh and correction

scripts/phase10_beliefs.py stores value, origin, monotonic observation time, generation fingerprint and validity. Fact.current invalidates stale observations. Only current observations are returned. Assumptions, derived forecasts, dependency IDs and outcome evidence are separate record fields. An unavailable fact returns None. An observation failure in the harness fails the trial. There is no online inference of dependencies, missing-data imputation or automatic update of permissions.

| Held-out question | Frozen | Refresh | Correction |
|---|---:|---:|---:|
| Will the invoice endpoint respond? |10/20|15/20|20/20|
| What files change on a settings write? |0/10|UNTESTED separately|10/10|

The service trials used healthy chains and transient faults at the endpoint, its parent or its grandparent. A remembered successful response was optimistic ten times. Checking local readiness missed five direct-parent failures. Requiring direct parents to be ready fixed all five without rejecting healthy invoices during grandparent faults. The two discovery discrepancies are identified in raw/final/correction.json. Eight discovery, twelve validation and twenty held-out trials used fresh fixtures and ports. Topology sizes recur across splits. The full observation including fingerprint took a median 19.60 ms on holdout. Each injected fault was removed and the fixture reverified. No pessimistic prediction or abstention on these twenty cases. These forecasts confer no authorization.

The second experiment deliberately injected a client assumption that writing settings regenerates output. The observed generated version stayed unchanged. Four discovery, six validation and ten held-out cases varied target version, missing manifest and backup. Median held-out observation latency was 0.154 ms. Native predictions were checked separately and the real plan was verified through completion. Both corrections are versioned shadow proposals. Neither changed runtime semantics. Holdouts test preselected rules on controlled perturbations, without evidence of autonomous discovery or generalization to unrelated services.

## Changed state and cost

All 40 stale generations in belief_events.jsonl were invalidated. The 110 refreshed real steps matched. Median refresh / planning milliseconds were Git 0.48 / 31.19, SQLite 0.44 / 33.40, files 0.18 / 36.58, HTTP 12.42 / 38.75. For repeated actions the first five elapsed times determined a median estimate. Against the first observation frozen, mean absolute error fell from 20.96 to 9.38 ms over 50 subsequent measurements. This estimates duration only. It does not estimate a probability of failure or authorize a cost rewrite.

The observed discrepancies were stale input, missing dependency, incorrect assumed effect, timing error and injected external changes. Unknown preconditions, unexplained side effects, failed observations, nondeterminism and unsupported behavior require investigation before reuse. No general detector was validated for these categories. The reported times measure readback after injection, not human diagnosis or elapsed time to learn a rule.
