# Simulation Ablations

## Measured in this phase

### Planner vs real snapshot search (Phase 4 suite)

| Metric | Planner | Snapshot |
|---|---:|---:|
| Solved | 21/30 | 13/30 |
| SQLite solved | 8/15 | 8/15 |
| SQLite exploratory ops | **12** | **23,227** |
| Total native ops | **34** | 26,718 |
| Wall | **10.7 s** | 181.2 s |
| Model tokens | 0 | 0 |

On SQLite, simulation reduces real exploratory operations ~1,900× at equal success.
Git snapshot results are invalid due to an incomplete clone adapter and are not used.

### Verifier on/off (Phase 3 fixed adapter, 20 dev tasks)

| Metric | DeepSeek native | DeepSeek verifier |
|---|---:|---:|
| Solved | **16** | 15 |
| Native ops | 40 | **29** |
| Prompt tokens | 10,992 | 10,171 |
| Completion/reasoning tokens | 34,832 / 34,452 | 34,427 / 34,125 |
| List cost | $0.0224 | $0.0221 |
| Wall | 826 s | 1,004 s |
| Invalid outputs | 6 | 0 |

Verification reduces native operations but not success; it adds wall time and one safe
abstention. Some provider empty-content failures remain.

### Interface repair

Invalid outputs 17→6 native, 17→0 verifier on 19 tasks; success unchanged. This is an
interface gain, not simulation intelligence.

### Counterfactual comparison

5 sealed tasks, 6 candidates: mean 3.4 valid alternatives, 0 unsafe-now. No integrated
selection policy, so no decision-benefit claim.

## Not run

Adaptive router, LLM goal translation, cross-system planner, advisor, Mini-SWE-Agent,
Fast Downward/OR-Tools task encodings. All are UNTESTED.

## Conclusion

Keep the deterministic planner and verifier; the snapshot comparison supports the
simulation advantage on SQLite. Remove nothing from the core. Do not add adaptive or
counterfactual orchestration until it beats the plain planner.
