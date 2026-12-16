# Phase 32 Reproduction Commands

Worktree `/Users/harshvardhansinghshekhawat/phase32-verifier`, branch `research/phase32-compositional-rule-discovery`, base `ef51efa` (Phase31 final), frozen implementation commit `2368dd3`, final results/report commit recorded in `git log`. CPU-only; no LLM calls or paid services. Pinned interpreter: `/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python` (CPython 3.12.15 with NumPy 2.5.5 for vectorized exhaustive candidate filtering). Phase28 learner/baseline and Phase31 artifacts are frozen/unmodified.

```bash
cd /Users/harshvardhansinghshekhawat/phase32-verifier
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
PYTHONPATH=. $PY -m phase28.build                       # native Phase27/28 fitters used by unchanged baseline/original candidates
PYTHONPATH=. $PY -m unittest -v phase28.test_discovery
PYTHONPATH=. $PY -m unittest -v phase32.test_phase32    # grammar expressibility, action accounting/snapshot isolation/determinism, oracle, leakage, late pair
# Final frozen evaluation (writes per-world jsonl; full840 ~432s wall on 4 workers, total final ~9.3min wall)
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=. $PY -m phase32.experiment \
  --out reports/phase32-compositional-rule-discovery/raw/final --jobs 4 \
  --sets historical150,fresh_targets,late_trigger,full840
PYTHONPATH=. $PY phase32/analyze.py reports/phase32-compositional-rule-discovery/raw/final \
  reports/phase32-compositional-rule-discovery/analysis.json
PYTHONPATH=. $PY phase32/extract_traces.py
```
Sets: `historical150` = all 150 Phase28 fresh+repeat worlds in `cooldown_latch`/`delay_window`/`alternate_bounds` (50 each); `fresh_targets` = newly seeded Phase32 worlds (`phase32-fresh-final-v1` + `v2`) with unique behavioral signatures, yielding 50 delay_window, 50 alternate_bounds, 26 cooldown_latch =126 (requested 50 latch; only 26 distinct signatures survived de-duplication against historical/prior new seed; no subset percentage is compared to 840 percentages); `late_trigger` = 2 pairs (4 worlds, limit102); `full840` = original Phase28 fresh420+repeat420 unchanged. Arms: A Phase28 Active100; B Phase32 expanded search replaying A's exact100 edges (0 new actions); C Phase32 search + history-sensitive equal-output history-pair/suffix probes within100 total actions. All arms use same evaluator worlds/tapes/truth and action accounting; no environment actions are free, snapshot token restore is free, every `try_step` (including branch steps) charges one action. Evaluator-only oracle is independent and called after predictions freeze; audit caps2000 candidates/50000 pairs/1s per world, cap returns UNRESOLVED. Frozen code hashes and search bounds are in `freeze.json`; `analysis.json` has all family/arm metrics, paired gains/losses/regression ids; `traces/` has representative records and late-trigger first-divergence checks.
