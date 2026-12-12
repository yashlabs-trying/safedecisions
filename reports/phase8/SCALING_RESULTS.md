# Matching scale

Five fresh CLI processes per row, medians in ms. Ranges give all observed variation
by extrema. With five samples the nearest-rank p95 is the maximum. Construction is
separate and measured once. Above 500 the representation switches to eight edges
per workload. The smaller edge count explains the discontinuity.

| Jobs | Edges | Phase 7 | Phase 8 | Phase 8 min–max | CPU | Solve | Verify | Reported peak KiB |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|10|100|33.43|22.81|19–24|5.55|0.54|0.01|11264|
|50|2500|153.51|26.99|26–28|9.66|0.70|0.06|14228|
|100|10000|353.38|46.01|39–47|25.56|0.97|0.06|16208|
|250|62500|1483.89|133.90|132–141|115.76|1.21|0.13|85956|
|500|250000|7051.39|499.03|479–558|478.95|2.01|0.34|335276|
|1000|8000|324.64|47.74|42–64|26.97|1.10|0.85|23780|
|5000|40000|1434.65|283.54|218–363|260.32|2.67|18.53|57156|
|10000|80000|2907.79|491.77|353–610|464.42|4.32|67.61|111320|

Reproduce with `python3 scripts/phase8_scale.py target/p8/base phase7` and
`python3 scripts/phase8_scale.py target/p8/engine phase8`. Existing keys resume.
Raw `scale_phase7.jsonl` and `scale_phase8.jsonl` are under raw. The generator
recreates the deploy edge order and seeded dependencies without the old cubic
edge scan. Linux wait4 peak RSS may include inherited Python pages before exec.
Per-child limits are 30 CPU seconds and 3500 MiB address space. No memory claim
for a separate long-lived service follows.

At 500, three of five new samples met 500 ms. The 7.05 s old CLI median on this
host differed from the previously published 3.09 s. The sessions were sequential
and host load varied. Treat their ratio cautiously. JSON load dominates at 500.
No dense run above 500 or breaking point was measured. The sparse cases favor
the free-slot shortcut and do not bound adversarial augmenting paths.
