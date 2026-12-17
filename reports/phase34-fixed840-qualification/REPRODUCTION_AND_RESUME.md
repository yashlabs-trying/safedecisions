# Phase 34 fixed840 reproduction, resume and validation commands
Worktree `/Users/harshvardhansinghshekhawat/phase34-fixed840-verifier`, branch `research/phase34-fixed840-qualification`, base results commit `f2ff349`; Phase34 selector `phase34/elimination.py` verified byte-identical to frozen `6f44642`. Local only; AutumnBench held out. Pinned CPU Python `/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python`.

```bash
cd /Users/harshvardhansinghshekhawat/phase34-fixed840-verifier
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
PYTHONPATH=. $PY -m phase28.build
# interrupt/resume validation on 4 worlds (interrupt after 4 committed rows, then resume; compare to uninterrupted)
rm -rf reports/phase34-fixed840-qualification/resume_test/int reports/phase34-fixed840-qualification/resume_test/full
PYTHONPATH=. $PY -m phase34_fixed.run_fixed --out reports/phase34-fixed840-qualification/resume_test/int --jobs 2 --world-limit 4 --interrupt-after-rows 4 --outname fixed840
PYTHONPATH=. $PY -m phase34_fixed.run_fixed --out reports/phase34-fixed840-qualification/resume_test/int --jobs 2 --world-limit 4 --outname fixed840
PYTHONPATH=. $PY -m phase34_fixed.run_fixed --out reports/phase34-fixed840-qualification/resume_test/full --jobs 2 --world-limit 4 --outname fixed840
# full fixed840: primary B32/P34 rows and secondary GATE rows, SQLite WAL synchronous=FULL, one atomic committed row per (world,arm);
# resuming the identical command after any interruption skips hash-valid rows and runs only pending/invalid rows.
PYTHONPATH=. $PY -m phase34_fixed.run_fixed --out reports/phase34-fixed840-qualification/raw --jobs 6 --outname fixed840
# resume command after interruption is exactly the same command again.
PYTHONPATH=. $PY phase34_fixed/analyze_fixed.py reports/phase34-fixed840-qualification/raw/fixed840.sqlite3 reports/phase34-fixed840-qualification/analysis.json
```
DB `raw/fixed840.sqlite3` has 840×3=2520 result rows (1680 primary B32/P34 +840 secondary GATE), all bound to manifest hash `1854c5ec…`, implementation hash `75103943…`, config hash `7b830f15…`; 0 failure records; manifest checks verify Phase32 IDs, 840 unique IDs, and scoring-tape digests match Phase32 full840 raw. Interrupt test: interrupted after4 committed rows (partial world), resume completed all12 rows, scores/descriptors/hashes matched uninterrupted run exactly (`resume_test/resume_test.json`).
