# Stitch Failure Atlas

## SQ-01 Changed mechanisms remain wrong
- 6/6 `changed` curriculum environments: internal behavior changes after repeated actions; cold model fails 80-step; memory cannot fix because change is unobserved until drift. Root: no integrated drift detection/correction; memory cannot compensate for a rule that becomes stale.
- Next experiment: combine drift monitor + versioned permanent-memory invalidation; measure first-error/detection latency.

## SQ-02 Stitch does not improve observation efficiency beyond parameterized cache
- 60-env run: real gains from exact/parameterized cache; Stitch only compresses a 23-rule corpus 1.647×. Root: no abstraction-to-application pipeline/graph IR translation; abstraction is syntactic and constants/entity parameters not mapped to environment semantics.
- Class: integration/representation, not a Stitch algorithm failure.

## SQ-03 Persistence implementation gap
- Persistent reload works with experimental pickle of compiled models, but production `LearnedWorldModel.to_rule_json()` has no deserializer; JSON-only reload cannot reconstruct executable rules. Unsafe pickle is not acceptable in production.
- Class: engineering/security gap.

## SQ-04 Validation overhead and negative transfer
- Warm path mean validation 29.2 actions vs cold discovery 89.5; memory saved discovery but added probes. Misleadingly similar candidates can pass some probes if the schema overlaps; 6 misleading envs completed, highlighting scope/validation limits.
- Class: verification coverage; requires stronger active falsification and drift tests.
