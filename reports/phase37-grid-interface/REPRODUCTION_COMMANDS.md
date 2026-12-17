# Phase 37 Grid Interface Reproduction Commands
Worktree `/Users/harshvardhansinghshekhawat/phase37-grid-verifier`, branch `research/phase37-grid-interface`, base Phase36 commit `6b918a1`; frozen implementation commit recorded in `freeze.json`/git log. Official runner pinned MARAProtocol commit `d0d4e9251151778415cc5195c5dfb8296a5ded24` at `/Users/harshvardhansinghshekhawat/autumnbench-pilot`.

```bash
cd /Users/harshvardhansinghshekhawat/phase37-grid-verifier
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
PYTHONPATH=. $PY -m phase28.build
PYTHONPATH=. $PY -m unittest -v phase34.test_phase34 phase37.test_phase37
PYTHONPATH=. $PY -m phase37.qualify
# Official one-task attempt (after freeze only; official repo local adapter registration adds autumn_phase37_grid_adapter):
cd /Users/harshvardhansinghshekhawat/autumnbench-pilot
PYTHONPATH=/Users/harshvardhansinghshekhawat/phase37-grid-verifier:/Users/harshvardhansinghshekhawat/autumnbench-pilot \
  ./venv/bin/python -m python_examples.autumnbench.run_no_server \
  agent=autumn_phase37_grid_adapter task_name=mfp 'envs=[7WWW9]' \
  data_dir=$PWD/python_examples/autumnbench/example_benchmark \
  output_csv=$PWD/phase37_pilot/results.csv logging_path=$PWD/phase37_pilot/logs \
  max_interaction_steps=100 render_mode=text seed=0
```
Adapter boundary translation: internal `(row,col)` top-left; runner click text is `click x y` with x=col,y=row; `GridAction.click(row,col).to_runner()` emits `click {col} {row}` and `from_runner` reverses it. Runner background `black` maps to observed `EMPTY` sentinel; runner `mask` maps to `MASKED`; `UNKNOWN` is reserved for future predictions. Synthetic qualification and replayable trace are in `reports/phase37-grid-interface/raw/synthetic_qualification.json` and `traces/replayable_return.json`; official attempt logs are saved in `/Users/harshvardhansinghshekhawat/autumnbench-pilot/phase37_pilot/`.
