# Phase 30 Reproduction Commands
Worktree `/Users/harshvardhansinghshekhawat/phase30-verifier`, branch `research/phase30-independent-verifier`, starting from frozen Phase 28 commit `74907db`. Frozen verifier code/thresholds/tests/manifest commit: `2e5b654` (no Phase28 learner files modified). Pinned interpreter: `/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python` (CPython 3.12.15; numpy/scipy for Spatial imports used by earlier phases). CPU-only; no LLM/paid APIs.

```bash
cd /Users/harshvardhansinghshekhawat/phase30-verifier
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
# Native Phase27/28 fitters (already built in this worktree; rebuild if needed)
python3 -m phase28.build
# Unit tests: stack b->d->a regression, SQLite hidden-token live test, scoped budget test
PYTHONPATH=. $PY -m unittest -v phase30.test_phase30
# Full fair experiment: historical840 (Phase28 fresh420+repeat420) + new420 unseen seed
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=. $PY -m phase30.experiment --out reports/phase30-independent-verifier/raw/run --jobs 4
# Independent analysis (coverage/errors, prefix-matched comparison vs Strict, bootstrap CIs, audit/failure categories)
PYTHONPATH=. $PY phase30/analyze.py
# Replayable failure traces + stack regression trace
PYTHONPATH=. $PY phase30/extract_traces.py
# Live SQLite test raw output
PYTHONPATH=. $PY phase30/sqlite_test.py > reports/phase30-independent-verifier/raw/sqlite_live_test.json
```
Snapshot/restore of already-created environment tokens is free. Every real transition in `IsolatedEnv.try_step` charges one action, including learning and verification and any branch exploration; each arm's total actions ≤100 is asserted by analysis (`budget_leq100=true`). Open-loop scoring uses two sealed 1,000-step schedules per world after model/candidate verdict is frozen; no evaluation observations or trajectories are available to verifier or candidate. Predeclared matched-coverage rule: for each world/tape compare only the first `min(len(arm), len(Strict), horizon)` answered steps; paired uncertainty interval = 4,000 resamples of worlds' per-world error-rate differences, deterministic seed 303030. Primary win predeclared: on new420 at 80 steps, lower error among answered than Strict Replay AND coverage ≥ Strict coverage AND total real actions ≤100.
