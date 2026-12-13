# Small-model decision study

**NO GO for a claim of improved agent intelligence.** Qwen2.5-1.5B-Instruct Q4_K_M selected the second request in every single-call condition, even with the correct manual forecast. This position bias limits what the test says about the underlying simulator. Additional reasoning changed some choices, but did not demonstrate a statistically reliable improvement.

## Protocol

Use one two-choice task from each of 16 deterministic evaluation environments. Each task pairs a request that changes state with one that fails. A fixed shuffle sets the answer positions. The model receives field bounds, a short description, both operations and the indicated hints. A disposable fixture independently executes the selected request. Decision correctness and task success coincide. There were six correct second positions. The forecasts in this experiment are from the original blind run, before opening the evaluation set for repair. The grader consumes the privileged ceiling or learned forecasts, not a training corpus of answers.

All single-call arms had the same model, deterministic decoding, choice grammar, two options, final execution allowance and output ceiling. Random exploration used two additional reset queries. The reasoning arm had up to 24 additional generated tokens followed by a constrained choice. Input lengths and actual compute therefore differ. Single-call arms are matched on number of calls and output limits. This was not an exact equal-FLOP experiment.

| Condition | Success and 95% Wilson interval | Calls | Input / output tokens | Fixture calls | Inference seconds | Seconds per success |
|---|---|---:|---:|---:|---:|---:|
| Direct |6/16 (18.5–61.4%)|16|1756 / 32|16|75.41|12.57|
| Extra reasoning |9/16 (33.2–76.9%)|32|4231 / 416|16|360.02|40.00|
| Random examples |6/16 (18.5–61.4%)|16|2192 / 32|48|87.23|14.54|
| Manual forecast |6/16 (18.5–61.4%)|16|1916 / 32|16|74.64|12.44|
| Adaptive forecast |6/16 (18.5–61.4%)|16|1916 / 32|16|83.66|13.94|
| Frontier API |BLOCKED|0|0|0|—|—|

Latencies include local model requests. Seconds per success also include grading and charged exploration. Forecasts were prepared in the earlier experiment. The table excludes one-time simulator discovery and task construction. All API fees were zero. Hardware electricity, labor and depreciation were not priced. There was no configured authorized frontier inference endpoint or credential. No substitute agent score was used.

At the matched six-success point, adaptive required 324.7 tokens per success versus 298 direct. No lower cost was demonstrated. The reasoning arm had five paired gains and two losses against direct (exact two-sided paired p = 0.453). Its higher accuracy point has no equal-accuracy simulation comparator. The direct and hinted conditions made identical decisions. The grammar and prompt are plausible contributors to positional preference. This experiment did not isolate their effects. Do not infer frontier equivalence, a general lack of value for simulation, or an RL improvement. See raw/agent.jsonl, agent_calls.jsonl and agent_summary.json.
