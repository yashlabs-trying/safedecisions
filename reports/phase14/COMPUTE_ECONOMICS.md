# Cost of an independently accepted decision

The fresh job took 1,705.39 wall seconds, 6,545.12 CPU seconds and peak RSS 2,077,632 KiB, including the 20-prompt language control in both modes. Model launch, staging and logging are included in this aggregate. Summed individual task arms took 1,520.95 s. Language requests took another 140.60 s. About 43.84 s remained for shared setup, logging, scheduling and shutdown. The one-task pilot used 61.51 s inside arms, with concurrent historical inference. The full job fit the budget. See [process measurements](raw/qualification.time) and [per-trial components](raw/final.jsonl).

| Arm | Wall s | CPU s | Wall s / optimal | CPU s / optimal | Tokens / optimal | Probes / optimal | Executed operations / optimal |
|---|---:|---:|---:|---:|---:|---:|---:|
| A |267.966|1049.618|14.887|58.312|327.56|0|3.78|
| B |279.406|1099.956|12.700|49.998|303.45|0|4.14|
| C |271.071|1055.896|11.786|45.909|277.22|14.61|4.35|
| D |497.853|1968.848|24.893|98.442|502.15|0|3.65|
| E |196.847|776.211|4.101|16.171|82.65|0.25|2.75|
| F |1.570|2.119|0.0327|0.0442|0|0.25|2.75|
| G |1.618|2.038|0.0337|0.0425|0|0.25|2.75|

Every numerator includes all 60 requests, unsuccessful and unsupported included. The server was already loaded for individual trials. The agent process peaked at 106,920 KiB across the interleaved arms. Peak RSS is shared and unsuitable for inferring isolated memory savings. Server CPU uses sampled process counters, so short intervals are noisy. No API bill. No pricing of laptop energy, labor or depreciation.

For F, construction took 224.0 ms, initial snapshot 82.8 ms, intent validation 14.8 ms, decision 12.3 ms, preflight 52.1 ms, physical execution 162.6 ms, artifact verification 937.5 ms and cleanup 32.8 ms. The decision clock nests typed model compilation, targeted observation, transition lookup and counterfactual search. Separate per-lookup latency was not instrumented. No retry or recovery cost. Verification dominated execution. G spent 20.1 ms in decisions. The small total difference between F and G cannot establish a stable speedup. G used slightly less CPU overall.

| Domain | A optimal / 10 | F optimal / 10 | A wall s | F wall s |
|---|---:|---:|---:|---:|
| Python |2|8|34.021|0.647|
| Git |2|8|46.408|0.383|
| SQLite |5|8|44.737|0.065|
| Files |2|8|49.922|0.076|
| Service |3|8|47.597|0.080|
| Workflow |4|8|45.281|0.318|

Each domain includes two unsupported requests. Economic gains against Qwen occur in all six observed families. Deterministic enumeration was cheaper in service and Python wall time. Historical public arithmetic solved all 63 in 0.583 s, faster than adding simulation.

## Amortization

F already costs less on the first complete sealed sweep than any model arm. It needs no model startup. In a separate [warm decision-only study](raw/warm.json) the median cold compile-and-plan time was 169.39 µs. Repeating decisions with a compiled intent 200 times per eligible case took a median 180.38 µs per decision. The latter rebuilds finite rules, never skips physical verification by claiming prior success, and was measured during inference. The warm path showed no positive per-decision saving, so no finite measured break-even can be claimed for this extra reuse. No full end-to-end warm server restart comparison or guaranteed speed ratio.
