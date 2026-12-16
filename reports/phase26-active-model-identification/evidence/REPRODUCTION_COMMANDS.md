# Phase 26 Reproduction Commands
Worktree `/Users/harshvardhansinghshekhawat/phase26-aami`, branch `research/phase26-active-adversarial-model-identification`, based on Phase25 `d4e7839`; Phase25-Q audit `7d5eaa5` read-only reference. Pinned venv Python `/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python` (numpy/scipy only for Spatial bridge); CPU-only, no LLM/paid APIs, no pushes, original implementations untouched.
```bash
cd /Users/harshvardhansinghshekhawat/phase26-aami
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
PYTHONPATH=. $PY phase26/run_dual.py     # primary fixed-candidate historical 21-env selection, all selectors/budgets
PYTHONPATH=. $PY phase26/run_fresh.py    # 30 new-seed fresh candidate-population selection benchmark
```
Primary results reproduce all21 dual-eval identities; real experiment actions/resets charged; evaluation seeds independent (primary schedule seed 920000+idx*137). No final evaluation trajectories used as selection experiments. Rival generation, missing-hypothesis reconstruction, full semantic verification were not implemented (documented in reports08-11,21,24). Fresh target100 not met; actual30 new-seed instances reported. No post-freeze engine/benchmark edits.
