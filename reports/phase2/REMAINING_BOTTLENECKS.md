# Remaining Bottlenecks (Phase 2)

1. **Local model capability dominates agent results.**
   Qwen2.5-0.5B succeeds only on single-step families (0/3 multi-step Git commits,
   1/3 delete orders). 30 min CPU for 19 tasks × 4 conditions. A 1.5B+ model or a
   better harness is required to test agent decision quality. *Impact:* highest.

2. **Model position bias / prompt sensitivity.**
   The model collapsed to choice 1; palette rotation was needed. Advisor previews
   increased tokens 43% with no gain. *Fix:* stronger model, few-shot/structured tool
   interface, not more simulation output.

3. **Verifier helps waste, not success.**
   Native ops -44% at equal success; no token reduction. *Impact:* real but not the
   primary product hypothesis.

4. **Git freshness check is expensive (32 ms).**
   Subprocess-bound; comparable to a commit. Per-action guards are impractical.
   *Fix:* native index/ref read or a single Git command; or guard only merges.

5. **SQLite model invariants are unindexed.**
   Model step 17.6 µs vs native 6.2 µs; compile 1.87 ms. *Fix:* indexed
   uniqueness/FK counters. Until then, SQLite is not a CPU-saving case.

6. **Git enforcement is not atomic.**
   Revalidation and Git command are separate; concurrent changes can race.
   *Fix:* native ref CAS/expected-old-value where possible; otherwise document/UNKNOWN.

7. **No general native-search baseline (condition G).**
   The router analysis is a cost model; it does not prove end-to-end savings against a
   native search. *Fix:* bounded native DFS with dry-runs for small tasks.

8. **Narrow domains and task count.**
   19 agent tasks, two schemas/repo shapes; no Kubernetes/Terraform/IAM/OpenAPI.
   Generalization is unproven.

9. **GUARD/agent integration is not per-step.**
   Receipts are demonstrated for single actions/plans but not integrated into the
   agent loop due overhead. *Fix:* plan-level receipt + revalidate before the first
   expensive action.

10. **Dense execution 0.87× reference.**
    Bounded (~2 µs at n=100); no agent-task evidence it matters. Deferred.

11. **Abstraction not implemented.**
    Search is tiny (≤34 states); compile dominates. Revisit only at 1k+ entities.

12. **No authenticated receipts / security sandbox.**
    Local trust boundary only; disposable dirs are not a security boundary.
