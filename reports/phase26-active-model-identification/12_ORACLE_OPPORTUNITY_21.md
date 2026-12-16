# Historical 21-Environment Oracle Opportunity
## Reproduction result (corrected)
All21 dual-model candidates rebuilt; dual eval reproduced21/21 exactly. Raw facts: symbolic candidate complete80=6/21, Spatial candidate=20/21, oracle=20/21; existing Phase25 D final selector already chooses Spatial when symbolic not validated latent and achieves complete80=20/21, complete1000=17/21, with **0 interactions**. The Phase25-Q audit's “6/21 existing selection” corresponds to symbolic-only candidate performance, not Phase25 D final selection; this Phase26 reproduction corrects that attribution. Therefore target≥17/21 was already satisfied by zero-action existing D on this subset; AAMI active methods match oracle20/21 (complete1000 17/21) at budget≥5 with1.57 mean actions and no avoidable false selections, but do not beat zero-action original/simplest on this subset. Both-wrong env (`p25_hybrid_hidden_composed_cf_4`) is incorrect selection for every method including oracle (oracle_complete80 false); no correct abstention (AAMI fallback selected, not abstained). At budget0 active E–I select only7/21 (6 correct+1 wrong), 14 unnecessary abstentions. Details/pers per env in `raw/dual_selection_results.json`; costs: 14 real distinguishing experiments, mean1.57 actions (collision2.14), search/compute seconds total.
## Historical budget table (selected counterexample; full in raw)
| Method | Budget | Selected | Complete80 | Complete1000 | Avoidable false sel | Correct abst | Unnecessary abst | Actions total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A_original | 0 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |
| B_random | 0 | 21 | 9/21 | 6/21 | 11 | 0 | 0 | 0 |
| C_simplest | 0 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |
| F_pairwise | 0 | 7 | 6/21 | 3/21 | 0 | 0 | 14 | 0 |
| G_collision | 0 | 7 | 6/21 | 3/21 | 0 | 0 | 14 | 0 |
| I_aami | 0 | 7 | 6/21 | 3/21 | 0 | 0 | 14 | 0 |
| J_oracle | 0 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |
| A_original | 5 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |
| B_random | 5 | 21 | 14/21 | 11/21 | 6 | 0 | 0 | 0 |
| C_simplest | 5 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |
| F_pairwise | 5 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 33 |
| G_collision | 5 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 33 |
| I_aami | 5 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 33 |
| J_oracle | 5 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |
| A_original | 25 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |
| B_random | 25 | 21 | 15/21 | 12/21 | 5 | 0 | 0 | 0 |
| C_simplest | 25 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |
| F_pairwise | 25 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 33 |
| G_collision | 25 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 45 |
| I_aami | 25 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 33 |
| J_oracle | 25 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |
| A_original | 100 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |
| B_random | 100 | 21 | 14/21 | 11/21 | 6 | 0 | 0 | 0 |
| C_simplest | 100 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |
| F_pairwise | 100 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 33 |
| G_collision | 100 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 45 |
| I_aami | 100 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 33 |
| J_oracle | 100 | 21 | 20/21 | 17/21 | 0 | 0 | 0 | 0 |

## Interpretation
This subset is an easy, carefully selected historical diagnostic dominated by observable math-affine models where Spatial candidate is clearly better and simplest heuristic already selects it. It validates AAMI mechanics (real distinguishing sequences, elimination, adaptive execution, honest failure on absent disagreement) but **does not demonstrate superiority over simple selection heuristics or Phase25 D baseline**. The original 6/21-vs-20/21 oracle narrative was based on symbolic-only baseline; corrected evidence shows selection on this subset is already solved at zero additional interactions. Target correctness is met mechanically; scientific value is establishing what selection can/cannot fix (cannot fix missing/wrong candidate population).
