# Phase 34 Reproduction Commands
Worktree `/Users/harshvardhansinghshekhawat/phase34-verifier`, branch `research/phase34-sequential-elimination`, base Phase33 `4f3e49c`, frozen implementation commit (see `git log`, freeze manifest in `freeze.json`). Local only; AutumnBench untouched/held out. CPU-only; pinned Python `/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python` (3.12.15+NumPy2.5.5).

```bash
cd /Users/harshvardhansinghshekhawat/phase34-verifier
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
PYTHONPATH=. $PY -m phase28.build
PYTHONPATH=. $PY -m unittest -v phase34.test_phase34
# historical150 (diagnostic dev scorecard; ~175s wall jobs6)
PYTHONPATH=. $PY -m phase34.experiment --out reports/phase34-sequential-elimination/raw/dev --jobs 6 --set historical150
# frozen fresh420 (generated once after freeze from seeds phase34-fresh-mixed-v1/v2; ~423s wall jobs6)
PYTHONPATH=. $PY -m phase34.experiment --out reports/phase34-sequential-elimination/raw/fresh --jobs 6 --set fresh_mixed
PYTHONPATH=. $PY phase34/analyze.py reports/phase34-sequential-elimination/raw reports/phase34-sequential-elimination/analysis.json
# late control (~4s)
PYTHONPATH=. $PY -m phase34.experiment --out reports/phase34-sequential-elimination/raw/late --jobs 4 --set late_control
```
Frozen config: exact pair-state BFS cap20,000 states/0.12s, max48 pair BFS per round; worst-case payoff `(scored behavior classes - largest predicted outcome group size)/new real action cost`, deterministic tie-break `(-score,cost,history,word)`; up to32 classes scored (approximation logged); exact descriptor dedupe + product-BFS equivalence proof up to40 descriptors, caps/unproved not merged; trigger after generic initial fixed prefix when >1 behavior class and affordable witness; one-probe disables live trigger after first experiment and spends rest on baseline planned trace continuation; repeated loops; gate uses same repeated trace/pool and unanimous-survivor prefix stop; hindsight diagnostic gets true correctness labels of current classes and chooses among the same experiments/snapshots/costs/budget (evaluator-only privilege). Budget100 real actions/world; existing edges/snapshot restore free, new real edges charged; baseline continuation preserved when no live trigger. Fresh overlap: 23 skipped against phase28 fresh/repeat and phase33 fresh; family counts shifted (cooldown14), same generators/no new mechanisms. Fixed840: attempted, not completed before runtime limit; no fixed840 result claimed (unfinished arm).
