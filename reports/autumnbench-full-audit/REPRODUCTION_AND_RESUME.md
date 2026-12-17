# AutumnBench Full Public Audit — Reproduction and Resume Commands
Worktree `/Users/harshvardhansinghshekhawat/autumnbench-audit-verifier`, branch `research/autumnbench-full-audit`, base Phase38 `bf53f4c`; frozen adapter/harness commit `6678226`; repaired-path runner commit `4e4d0c3`/git log. Official runner: `/Users/harshvardhansinghshekhawat/autumnbench-pilot`, BasisResearch/MARAProtocol commit `d0d4e9251151778415cc5195c5dfb8296a5ded24`, local adapter-only registration in `python_examples/autumnbench/evaluation_controller.py`. Data: official `manifest_public.json` (60 tasks,20 worlds,20 per family) under `example_benchmark`; full129/43 manifest not public (other manifests403). Python3.13 official interpreter prebuilt for AutumnBench; audit analysis Python3.12.15.

```bash
cd /Users/harshvardhansinghshekhawat/autumnbench-audit-verifier
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
# Synthetic protocol fixtures (MFP automatic learner, planning noop+quit, CD naive submit): 14/14
PYTHONPATH=/Users/harshvardhansinghshekhawat/autumnbench-audit-verifier:/Users/harshvardhansinghshekhawat/autumnbench-pilot \
  /Users/harshvardhansinghshekhawat/autumnbench-pilot/venv/bin/python phase39/qualify_synthetic.py
# Full repaired public60 run (resumable SQLite; rerun same command skips valid rows):
PYTHONPATH=. $PY phase39/run_tasks.py --out reports/autumnbench-full-audit/raw/full_public_v2 --timeout 120
# Analysis/matrix/timing:
PYTHONPATH=. $PY phase39/analyze.py
```
Durable DB `raw/full_public_v2/run.sqlite3` bound to manifest/impl/config hashes; each task row committed on completion; attempts table preserves failures; one retry only for infrastructure. **Run v1 `full_public_v1` is preserved**: relative task/output/log paths resolved against official runner cwd caused all60 rows `infrastructure_failure` before outcomes read (79.8s); fixed absolute path resolution gave new run ID v2 (40.1s) per freeze policy. Adapter/learner unchanged between v1/v2. Per-task logs/outcomes in `raw/full_public_v2/task_*`; failure matrix `failure_matrix.csv`; traces `traces/representative.json`; timing/scorecards separate files. No hidden answer/program manually opened; official environments/scorer accessed them only internally. Other128 tasks from prior pilot instruction: only59 other public tasks available; 69 of full129 unavailable.
