# Transfer and Invalidation

- Promotion is gated by an independent `audit_adapter` probe budget (25) rather than frequency/compression. Cross-family/candidate rules were rejected (50 and 74 negative-transfer rejections in parameterized/persistent runs).
- Exact cache reused only identical signatures; parameterized reuse matched operation/observation schema and required revalidation; changed/misleading environments sometimes rejected and cold-discovered.
- Invalidation: experimental memory has per-record invalidations/uses fields but no automated drift-driven permanent invalidation; changed-after-deployment 6/6 remain failing. No claim that stale knowledge is fully corrected across restarts.
- Stitch abstraction promotion is not implemented: Stitch's inventions are syntactic and lack semantic validation; promoting them without counterexample testing would risk reusable hallucinations. Any future promotion must run adversarial validation per mechanism and persist invalidation conditions.
