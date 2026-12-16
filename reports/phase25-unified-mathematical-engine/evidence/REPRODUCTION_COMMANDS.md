# Phase 25 Reproduction Commands
Worktree: `/Users/harshvardhansinghshekhawat/phase25-unified`, branch `research/phase25-unified-mathematical-world-engine`, starting from Phase24 `32f20a6`; Spatial IR source audited/reproduced from `/Users/harshvardhansinghshekhawat/spatial-ir-research` commit `b558f3f`. Use the existing Spatial IR venv Python for numpy/scipy (no external LLM/paid APIs; CPU only; no production/Rust or original-repo changes; no pushes).

```bash
cd /Users/harshvardhansinghshekhawat/phase25-unified
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
# 1. Group 1: historical Phase24 100 environments, configs A-I, budget100 (900 runs)
PYTHONPATH=. $PY phase25/run_suite.py --suite phase24 --configs A,B,C,D,E,F,G,H,I --budgets 100 --timeout 2.5 --out reports/phase25-unified-mathematical-engine/raw/group1_phase24_b100.json
# 2. Group 3: fresh sealed Phase25 100 environments, configs A-I, budget100 (900 runs)
PYTHONPATH=. $PY phase25/run_suite.py --suite sealed25 --configs A,B,C,D,E,F,G,H,I --budgets 100 --timeout 3 --out reports/phase25-unified-mathematical-engine/raw/group3_sealed25_b100.json
# 3. Group 2: actual Spatial IR discovery/hidden-state reproduction (own 36 synthetic ODE envs; budgets100,1000)
PYTHONPATH=. $PY phase25/reproduce_spatial_ir.py
# 4. Direct mathematical adapter transfer checkpoints 0/10/25/50/100
PYTHONPATH=. $PY phase25/math_adapter_transfer.py
# 5. Engine-level math curriculum (ran 889s; 58/100 training timeouts, 0 memory writes; documented failed/inconclusive experiment)
PYTHONPATH=. $PY phase25/run_math_curriculum.py --budget 80 --eval_budget 80 --timeout 2
# 6. Observation-efficiency staged 10-env subset, budgets10..1000 (350 runs)
#    ids: p25_disc_hidden_fsm_0,p25_disc_hidden_permissions_0,p25_math_affine2_0,p25_math_affine2_1,p25_hybrid_hidden_composed_cf_0,p25_hybrid_hidden_state_alias_0,p25_interact_hidden_two_indep_0,p25_interact_hidden_coupled_counters_0,p25_amb_stochastic_0,p25_amb_irregular_0
PYTHONPATH=. $PY phase25/run_suite.py --suite sealed25 --ids "<ids above>" --configs A,B,D,E,G --budgets 10,25,50,100,250,500,1000 --timeout 1.5 --out reports/phase25-unified-mathematical-engine/raw/observation_efficiency_staged.json
# 7. Separate oracle diagnostics on six failed missing-36 environments
PYTHONPATH=. $PY phase25/oracle25.py
```
Seeds/budgets/timeouts/manifests are in `raw/sealed25_manifest.json`, `raw/derived_summary.json`, raw records. Exact `missing36_ids` derived from Phase24 analyst mapping; full matrix `raw/missing36_matrix.json`. Frozen core commit `4ceaa8e`; auxiliary post-freeze scripts `math_adapter_transfer.py`, `oracle25.py` run for dedicated diagnostics; no frozen core engine/benchmark code changed after group1/group3 runs. Peak RSS ~127 MiB; recorded active experiments ~29 min under 4h budget. One engine-level math curriculum took889s and produced only timeout/flat results (preserved). No post-freeze engine/benchmark edits.
