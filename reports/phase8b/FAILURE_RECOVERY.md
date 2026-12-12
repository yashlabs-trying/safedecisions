# Failure handling

Run `python3 scripts/phase8b_retest.py recovery` with SD_BIN pointing at the
audited executable. Five seeds for each of ten changes, paired by seed with
the same intervention and resource limits. See raw/recovery.jsonl.

| Strategy | Verified | Bounded no plan | Median recovery ms |
|---|---:|---:|---:|
| Local then full |45|5|51.64|
| Full |45|5|51.58|

Recovery in scripts/phase8_recover.py:34–98 drops satisfied writes only when the
remaining preconditions hold and simulation reaches the expected goal. The whole
sequence must be verified again before use. There is no material median advantage.
Reduced capacity is a real no-plan outcome for these fixture bounds.

The Rust API exposes typed EngineError, incomplete searches and three safety
verdicts. Fixture outcomes include VERIFIED_SUCCESS, STATE_CHANGED, TIMEOUT,
RESOURCE_EXHAUSTED, EXECUTION_FAILURE, VERIFICATION_FAILURE, SEARCH_EXHAUSTED,
UNKNOWN, UNSUPPORTED and BOUNDED_INFEASIBLE. PROVEN_INFEASIBLE is reserved for
exact allocation routes. There is no single uniform error envelope across all
legacy CLI commands. A check failure is never a permission grant. A failed real
step stops the fixture. Cleanup discards the temporary environment. This is not
rollback for an external installation. Underlying graph solvers do not expose
cooperative cancellation. Use process supervision for long operations.
