# Matched first-action experiments

scripts/phase8_compare.py rotates direct UCS (A), isolated physical alternatives (B) and simulated alternatives (C). All modes check the selected plan, fingerprint before actions, execute and verify. B and C enumerate the same first choices and solve suffixes. Setup excluded. Five matched seeds per family. raw/ablation.jsonl stores all 75 rows.

| Family | Median wall ms A / B / C | Median CPU ms A / B / C | Probes saved per C vs B | C planning overhead vs A per probe ms |
|---|---|---|---:|---:|
| Git |139.63 / 257.89 / 198.60|110.27 / 195.75 / 130.94|3|18.60|
| SQLite |45.48 / 84.09 / 82.38|16.87 / 31.65 / 27.00|2|18.32|
| Files |58.96 / 81.83 / 76.99|35.06 / 43.64 / 38.66|1|15.51|
| HTTP |631.64 / 738.50 / 627.18|548.46 / 603.38 / 521.63|2|16.75|
| Cross |766.92 / 902.94 / 859.97|699.13 / 782.35 / 717.95|5|19.57|

C avoided 65 physical probes. The last column estimates the per-probe cost needed to offset extra simulated planning over A when exploration is required. It uses differences of medians divided by candidate count. For B versus C the measured median planning savings were 54.98, 3.36, -0.31, 3.83 and 106.92 ms in table order. Git and cross-system show the clearest planning benefit. Service and execution noise can dominate wall time. Kernel write-byte medians were zero, so physical storage savings remain unestablished. No isolated recovery-cost benefit demonstrated.

No decision cost improvement. Direct planning already avoids exploratory writes. No selective policy was retained or benchmarked separately. Do not infer savings against direct UCS or any language model. Snapshot measurement covers cold-start topologies only.
