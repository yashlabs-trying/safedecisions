# Phase 38 Grid Failure Audit Reproduction Commands
Worktree `/Users/harshvardhansinghshekhawat/phase38-grid-verifier`, branch `research/phase38-grid-failure-audit`, base report commit `913d347` (frozen implementation `f41ff6a`; official runner pinned MARAProtocol `d0d4e9251151778415cc5195c5dfb8296a5ded24`). Offline only; hidden answer, `.sexp` program, official scoring, and other128 tasks never accessed. Uses saved public trace `/Users/harshvardhansinghshekhawat/phase37-grid-verifier/reports/phase37-grid-interface/official_attempt_retry/task_stdout.log` plus saved prediction/unresolved logs.

```bash
cd /Users/harshvardhansinghshekhawat/phase38-grid-verifier
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
# Offline replay needs official protobuf stubs and frozen Phase37 adapter code:
PYTHONPATH=/Users/harshvardhansinghshekhawat/phase38-grid-verifier:/Users/harshvardhansinghshekhawat/autumnbench-pilot \
  /Users/harshvardhansinghshekhawat/autumnbench-pilot/venv/bin/python phase38/audit.py
PYTHONPATH=. $PY -m unittest -q phase38.test_phase38
```
Outputs: `analysis.json` (full replay, counts, timeline, transitions, diagnostics), `traces/first_contradiction.json`, `TRANSITION_TABLE.md`, `FINAL_VERDICT.md`. Replay uses the exact frozen adapter `Phase37GridAdapterServicer.Initialize/Reset/Act/Feedback` and GridLearner; no official environment or hidden file is opened. Note the saved logs lack per-candidate descriptors/elimination witnesses, so candidate list/witness is reconstructed deterministically from frozen code; public observations remain distinguished from reconstructed predictions.
