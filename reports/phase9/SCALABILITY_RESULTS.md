# Structured assignment scale

Cold medians, 5 runs per executable and graph. D is dense, S is degree eight. Time in ms, RSS in KiB. Every executed case verified. Matching uses no generic search states. Model generation excluded, recorded separately. See raw/scale.jsonl for bytes, hashes, grounding count, CPU, block counters and timing decomposition. raw/summary.json includes ranges.

| Graph | n | Reference wall | RC wall | Load | Projection + compile | Match | Verify | CPU | RSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|D|10|24.05|26.33|2.88|2.59|0.006|0.020|0|3800|
|D|50|30.77|32.08|8.76|2.80|0.015|0.037|0|6412|
|D|100|46.31|50.33|23.52|5.63|0.062|0.071|20|16188|
|D|250|225.37|239.26|173.18|23.25|0.248|0.158|190|85920|
|D|500|663.07|767.84|598.84|93.63|1.035|0.472|730|335000|
|S|10|24.48|26.41|2.94|2.11|0.004|0.021|0|3632|
|S|50|29.61|27.18|3.61|2.96|0.008|0.055|0|4056|
|S|100|24.03|26.83|4.58|2.30|0.011|0.054|0|4364|
|S|250|30.34|34.39|7.22|6.01|0.028|0.148|10|5816|
|S|500|37.70|37.35|10.58|6.41|0.060|0.313|10|8516|
|S|1000|59.59|56.97|19.00|12.93|0.161|1.289|20|13868|
|S|5000|223.02|210.19|102.68|63.28|1.494|18.357|180|57148|
|S|10000|383.01|409.99|176.09|109.26|2.600|56.309|370|111292|

Preflight stopped dense 1,000, 5,000 and 10,000 before allocation. Their RESOURCE_EXHAUSTED rows are generator refusals, not engine timings. The 300,000-edge ceiling allows at most 547 square dense jobs by count alone, with byte limits potentially earlier. The measured successful endpoint is 500 dense and 10,000 sparse. No physical breaking point established. The scale harness set 1 GiB AS, 20 CPU seconds and 30 wall seconds per child. Dense 250 met the median target, dense 500 missed it. Sparse medians met the stated targets.
