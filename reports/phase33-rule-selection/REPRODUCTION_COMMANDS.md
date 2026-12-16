# Phase 33 Reproduction Commands

Worktree `/Users/harshvardhansinghshekhawat/phase33-verifier`, branch `research/phase33-rule-selection`, base Phase32 commit `89e7301`, frozen implementation commit `cec91b7`; final results/report commit in `git log`. Local only, no push. CPU-only; pinned Python `/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python` (3.12.15 + NumPy 2.5.5). Phase28 learner, Phase32 grammar/evaluator/world manifests are frozen; no family/world labels/truth enter selector interface. AutumnBench untouched/held out.

```bash
cd /Users/harshvardhansinghshekhawat/phase33-verifier
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
PYTHONPATH=. $PY -m phase28.build
PYTHONPATH=. $PY -m unittest -v phase33.test_phase33
# 54-case offline diagnosis (true environment/post-run audit used offline only)
PYTHONPATH=. $PY phase33/audit54.py
# frozen fresh worlds already generated once immediately after cec91b7 (see fresh_manifest.json)
# final arms A-E evaluation (n=1414 worlds; ~1018s wall on 6 workers):
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=. $PY -m phase33.experiment \
  --out reports/phase33-rule-selection/raw/final --jobs 6 \
  --sets historical150,fixed840,late_trigger,fresh_mixed
PYTHONPATH=. $PY phase33/analyze.py reports/phase33-rule-selection/raw/final \
  reports/phase33-rule-selection/analysis.json
```
Seeds: fresh mixed suite frozen seeds `phase33-fresh-mixed-v1` (400 kept,20 overlap-skipped) + `v2` (20 kept,1 skipped) =420, overlap-checked by behavior signature/id against phase28 fresh420/repeat420 and Phase32 fresh targets126; same Phase28 generators, no new mechanism families, so family counts shifted somewhat (e.g., cooldown16 instead of25; recorded in `fresh_manifest.json`). Arms: A Frozen Phase32 B original ranking/original baseline evidence; B same traces/pools revised normalized-complexity ranking; C new Phase33 probe policy original ranking/original gate; D new probes+revised ranking/original gate; E identical traces/pools as D with unanimous-disagreement gate stopping at first disagreeing output. New probe policy preserves B's planned baseline trace edges unless an alternative probe exceeds predeclared relative+absolute score margin (0.10*planned+0.05); sample up to10 survivors; behavior equivalence approximated by bounded reference words; every real transition charged, snapshot restore free, actions≤100. Revised ranking: unified normalized complexity (compose loses representation base12 offset; old descriptors retain Phase28 complexity; ties descriptor repr). Matched-coverage error: first min(len(A),len(arm),80) answered steps per tape; paired world bootstrap4000 seed3333; positive arm-minus-A is worse. Audit caps:2000 candidates/50000 reachable-pair states per candidate; UNRESOLVED if cap. Full artifacts in `raw/final`, `analysis.json`, `raw/audit54.json`, `raw/rank_policy_dev.json`, `fresh_manifest.json`, `traces/`.
