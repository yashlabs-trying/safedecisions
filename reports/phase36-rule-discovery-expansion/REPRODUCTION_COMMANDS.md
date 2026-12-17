# Phase 36 Reproduction and Resume Commands
Worktree `/Users/harshvardhansinghshekhawat/phase36-verifier`, branch `research/phase36-rule-discovery-expansion`, base `3436eed`; frozen code commit `868c6ab`; final commit in `git log`. Local only; AutumnBench held out; pinned CPU Python `/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python`. Frozen Phase34 selector (`phase34/elimination.py` matches6f44642), prediction policy,100-action budget, evaluator unchanged; Phase36 only injects a new candidate-pool builder (`phase36/rules.py`) via monkeypatch during Arm D.

```bash
cd /Users/harshvardhansinghshekhawat/phase36-verifier
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
PYTHONPATH=. $PY -m phase28.build
# fixed840 A/D resumable SQLite (each completed row committed; rerun exact same command resumes missing/invalid rows)
PYTHONPATH=. $PY -m phase36.experiment --mode fixed840 --out reports/phase36-rule-discovery-expansion/raw/fixed840 --jobs 6
# fresh420 generated after freeze (stratified overlap replacement preserves canonical family counts)
PYTHONPATH=. $PY -m phase36.experiment --mode fresh_generate --out reports/phase36-rule-discovery-expansion/raw/fresh
PYTHONPATH=. $PY -m phase36.experiment --mode fresh --out reports/phase36-rule-discovery-expansion/raw/fresh --jobs 6
# target152 B/C diagnostic on identical frozen-A final evidence (not live actions; separate script)
PYTHONPATH=. $PY phase36/diagBC.py
# late control and transfer challenge
PYTHONPATH=. $PY -m phase36.experiment --mode late --out reports/phase36-rule-discovery-expansion/raw/late --jobs 4
# transfer worlds are in raw/transfer/transfer_worlds.json; runner invoked via phase36.experiment.run (see raw/transfer)
PYTHONPATH=. $PY phase36/analyze.py --fixed-db reports/phase36-rule-discovery-expansion/raw/fixed840/fixed840.sqlite3 --fresh-db reports/phase36-rule-discovery-expansion/raw/fresh/fresh.sqlite3 --transfer-db reports/phase36-rule-discovery-expansion/raw/transfer/transfer.sqlite3 --out reports/phase36-rule-discovery-expansion/analysis.json
```
Freeze: `freeze.json` hashes rules/oracle/transfer/experiment and search bounds; post-freeze late-control fixes (tickfn plumbing in oracle/experiment) and reporting scripts are listed. Fresh manifest: 420 worlds, exact canonical family counts/proportions preserved, overlaps replaced from extra seeds (phase36-fresh-mixed-v1/2/3; over32+394+126 skipped); fresh world source is Phase28 generators, no new mechanism families. Transfer36: 12 gated readout +12 periodic reset +12 affine counter instances with parameter ranges/action-role orders outside Phase28 training but inside search bounds; same primitives, not brand-new mechanism composition. Peak RSS was not instrumented by the runner; CPU/action/candidate/timeout counts are stored per row. Raw DBs: fixed840, fresh, transfer, late, target152, diagBC_target152.json; traces representative.json.
