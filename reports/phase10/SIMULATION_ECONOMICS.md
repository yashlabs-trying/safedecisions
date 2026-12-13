# Track E

scripts/phase10.py economics reuses scripts/phase8_compare.py on identical seeds, five rotations of four policies over five domains. A uses direct UCS. B copies the stopped fixture for each eligible first action and plans a suffix. C substitutes modeled steps for physical probes. D runs A again because these fully observed, deterministic instances already have a sufficient exact cost search. D tests a bypass decision. It is neither a new solver nor a learned selector.

Every policy passed the same plan check, fingerprint checks, real execution and independent final verification on all 25 cases. Each incurred 180 declared cost units in total. No inference. Per-policy totals and median ms per verified objective follow.

| Environment and policy | Planning median | Through verification median | Lifecycle median | Lifecycle total s | CPU total s | Real operations | Exploratory real / simulated |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cold A |62.02|413.91|447.10|26.434|22.151|154|0 / 0|
| Cold B |210.15|661.83|692.24|32.372|23.898|219|65 / 0|
| Cold C |234.01|637.87|672.78|29.648|21.779|154|0 / 65|
| Cold D |64.08|414.60|447.25|24.605|20.419|154|0 / 0|
| Reset A |27.30|154.00|172.54|11.290|9.426|154|0 / 0|
| Reset B |90.91|331.40|347.61|14.134|11.501|219|65 / 0|
| Reset C |80.00|259.43|287.59|13.663|10.816|154|0 / 65|
| Reset D |26.21|161.33|177.91|11.612|9.838|154|0 / 0|

Planning includes state extraction, domain creation, subprocess communication, compilation and solving. Verification wall includes planning. Cold lifecycle includes construction and cleanup. scripts/phase10_warm.py reuses one stopped image per seed and charges restoration, verification of initial identity, cleanup and template integrity to each trial. One-time shared setup was 346 ms across 25 images. No live service or running database was cloned. CLI processes are still fresh. CPU includes child CPU and cleanup after fixture entry, excluding setup. Child RSS is a cumulative high-water mark. Host speed varied considerably between runs. Do not attribute the cold versus reset gap solely to caching, or the A versus D gap to policy improvement. See raw/final/economics.jsonl, warm.jsonl and metrics.json.

C saved 65 physical probes and 2.72 s cold lifecycle versus B. Git planning improved from 373 to 287 ms and cross-system from 710 to 410 ms. HTTP got slower. Warm Git total median fell from 348 to 288 ms, while cross-system rose from 1092 to 1161 ms. No broad 2× gain for simulated exploration. Bypassing probes with D did exceed 2× on reset SQLite (90.71 to 43.21 ms). Direct planning already gets that benefit. Direct UCS itself simulates transitions.

## Decision rule within the evidence

Use L0 exact matching for the validated shape. Otherwise check L1 prerequisites and invariants, use L2 modeled transitions in direct planning, and retain final verification. An attained lower bound of one unit per mandatory job leaves zero cost benefit from L3 exploration. For these UCS cases an extra preview also yielded zero measured cost improvement. When choosing between otherwise equivalent first-action probes, compare avoided measured execution and recovery time with extra simulation and observation time. No reliable failure distribution was established, so the experiment does not price uncertain recovery or grant a global optimum on that basis. Escalate to L3 for useful alternatives only when the model supports them. For stale evidence refresh L4 through authorized observations. Unresolved effects remain UNKNOWN. No automatic physical probing or L5 inference.
