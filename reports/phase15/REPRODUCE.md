# Reproduction

Run from the repository root with Linux line endings. Archive verification uses Python with assertions enabled and regenerates summary.json and experience.jsonl.

```sh
python3 experimental/phase15/review.py
```

For new measurements use a disposable copy with an empty reports/phase15/raw directory. Trial scripts resume existing rows. Preserve all earlier archives. Use the [Phase 14 prerequisites](../phase14/REPRODUCE.md), existing offline Cargo cache, Phase 10–13 release controls including target/p11/F-sustain11, Git, Python, GNU time and the local model setup in experimental/phase13/model.sh. Commands assume the same WSL environment. Prebuilt binaries and weights are outside Git.

```bash
set -euo pipefail
D=experimental/phase15
P=reports/phase15/raw
mkdir -p "$P"
python3 "$D/baseline.py"
bash "$D/regress.sh"
bash "$D/build.sh"
python3 "$D/world.py"
python3 "$D/study.py" dev2
python3 "$D/study.py" diag2
/usr/bin/time -v -o "$P/pilot.time" bash "$D/run.sh" study pilot
python3 "$D/control.py" >"$P/paired.txt"
/usr/bin/time -v -o "$P/final.time" python3 "$D/study.py" final >"$P/final.txt"
/usr/bin/time -v -o "$P/models.time" bash "$D/run.sh" models >"$P/models.txt"
python3 "$D/checks.py" >"$P/security.txt"
python3 "$D/reuse.py" >"$P/reuse.txt"
/usr/bin/time -v -o "$P/challenge.time" python3 "$D/challenge.py"
python3 "$D/incremental.py"
python3 "$D/clarify.py"
python3 "$D/review.py" >"$P/analysis.txt"
```

The original dev and diag traces predate disabling optional Git locks. The original E pilot used binary confirmation before numbered proposals. Rerunning the final code will use the corrected behavior. These exploratory files are excluded from sealed estimates. Hardware timings and model output can vary. The combined jobs completed within the time budget. No extended 8–12 hour soak was run.
