# Phase 31 Reproduction Commands
Worktree `/Users/harshvardhansinghshekhawat/phase31-verifier`, branch `research/phase31-action-verification`, base Phase30 results commit `3beac7e`. Frozen implementation commit: `068f65b` (Phase28 learner and Phase30 verifier/baselines untouched). Pinned CPU interpreter: `/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python` (CPython3.12.15 with numpy/scipy). Build native fitters once in this worktree. Snapshot/restore of an existing node is free (`IsolatedEnv`/`Phase31Env` public snapshot tokens); every real `tick` transition, including setup/replay/verification, costs one action. Branching copies share persistent nodes and only new transitions are charged. Verifier receives only public observations/action labels/evidence ledger; scoring tapes/truth/family labels/audit stay evaluator-only.

```bash
cd /Users/harshvardhansinghshekhawat/phase31-verifier
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
PYTHONPATH=. $PY -m phase28.build
PYTHONPATH=. $PY -m unittest -v phase31.test_phase31   # stack b->d->a, SQLite deferred immediate-agrees/later-exposes, sequential budget, new families
# Development-only grouping comparison (historical840 + Phase30 new420):
PYTHONPATH=. $PY -m phase31.experiment --out reports/phase31-action-verification/raw/dev --jobs 4 --dev --claim_policy suffix1
PYTHONPATH=. $PY -m phase31.experiment --out reports/phase31-action-verification/raw/dev_state --jobs 4 --dev --claim_policy state
PYTHONPATH=. $PY phase31/analyze.py reports/phase31-action-verification/raw/dev_state reports/phase31-action-verification/raw/dev_state/analysis.json state
# Frozen final evaluation (historical840 regression + fresh420 seed + separately scored new-family40):
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=. $PY -m phase31.experiment \
  --out reports/phase31-action-verification/raw/final --jobs 4 --claim_policy state
PYTHONPATH=. $PY phase31/analyze.py reports/phase31-action-verification/raw/final reports/phase31-action-verification/analysis.json state
PYTHONPATH=. $PY phase31/extra_summary.py > reports/phase31-action-verification/transfer_segments_fresh.stdout
PYTHONPATH=. $PY phase31/extract_traces.py
# Live SQLite controls:
PYTHONPATH=. $PY -m phase30.sqlite_test > reports/phase31-action-verification/raw/sqlite_immediate.json
PYTHONPATH=. $PY phase31/sqlite_deferred.py > reports/phase31-action-verification/raw/sqlite_deferred.json
```
Freeze: `phase31/freeze.json` SHA-256 hashes all frozen Phase31 source files, policy `state` (group key = frozen candidate state before action, action-specific immediate output), min_support=1, seed `phase31-action-verification-fresh-v1`. Historical Strict Replay reproduction in dev and final: 816 wrong /45,743 answered /186 exact80 on840 worlds. Fresh seed has420 instances with zero signature overlap vs historical840 and Phase30 new420; structurally new challenge families: `token_ledger` and `residue_gate`, 20 instances each, absent from learning/dev.
