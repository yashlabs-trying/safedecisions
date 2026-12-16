# Independent Dual-Engine Verification
## Implemented
For configs G+ (and logged in D–I), `Phase25Constructor._compare_models` compares the symbolic/Graph model and the Spatial IR difference model on up to 27–30 generated action sequences (single/repeated/alternating patterns) and counts comparisons/disagreements. Runner preserves both `phase25_prev_model` and `phase25_spatial_model` and evaluates each independently on the 1000-step primary strict schedule (`dual_eval`), enabling audit classifications. Agreement is never treated as empirical truth; both-wrong/agreeing cases are explicitly counted.

## Results (both-model subsets)
| Suite/config | Both models | Both correct ≥80 | Symbolic correct/Spatial wrong | Spatial correct/Symbolic wrong | Both wrong | Both wrong + agreeing |
|---|---:|---:|---:|---:|---:|---:|
| Group1 historical (100 envs), D–I | 11 | 5 | 0 | 0 | 6 | 6 |
| Group3 fresh sealed25, D–I | 21 | 6 | 0 | **14** | 1 | 1 |

Sequence comparisons: Group1 303 comparisons/config with **0 disagreements**; Group3 576 comparisons/config with **75 disagreements**. On the noisy fresh dynamic environments, disagreements occurred (75 over 21 common-model envs) and Spatial was correct in 14/21 cases where symbolic was wrong; on Group1 both models mostly agreed—including **6 environments where both engines agreed on an incorrect explanation** (and 1 such case fresh). This explicitly proves agreement does not imply truth and demonstrates correlated/shared validation failure (both use observed transitions/finite schedules and can share assumptions).
- Dual-engine disagreement as an early-warning signal: on fresh math-dynamic envs, disagreements flagged 75 sequence-level differences and identified 14 cases where symbolic failed and Spatial succeeded, but config G did **not** improve success over F/E (identical metrics) because disagreement was logged, not converted into action selection/rejection (and symbolic validated latent models took precedence). On historical envs no disagreements occurred among common models, so warning coverage is zero there; both-wrong agreement is a key unresolved failure.
- `dual_eval` classification and sequence logs are in raw `group1_phase24_b100.json`/`group3_sealed25_b100.json`. Shared assumptions: observed-state sufficiency, finite-schedule validation, deterministic action transitions, conforming polynomial/affine model class; both engines can accept a self-consistent wrong explanation when evidence does not distinguish it.
