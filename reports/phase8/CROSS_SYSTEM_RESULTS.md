# Cross-system results

Eight of eight designated feasible releases passed all checks. Wall times include
setup and cleanup. Per-case evidence and observed states are in `raw/sealed_<id>.json`.

| ID | Operations | Cost | HTTP processes | Wall ms | Outcome |
|---|---:|---:|---:|---:|---|
|41|23|24|7|1885|Upgrade verified|
|42|21|24|6|2115|Old readers stopped and new version verified|
|43|23|24|7|1676|Version-one rollback verified|
|44|13|13|6|901|Replanned after file and record changes|
|45|21|22|7|1795|Replanned after service loss|
|46|0|—|—|39|Dependency cycle, frontier exhausted|
|47|23|23|7|1728|Replanned after a ref change|
|48|14|14|5|791|Recovered interrupted pick and partial migration|
|49|13|17|5|917|Costed upgrade verified|
|50|0|—|—|60|Capacity insufficient, frontier exhausted|

Events for 44, 45 and 47 were injected after planning and before execution.
Case 43 starts from a coherent newer version, not a mid-transaction crash.
Case 45 does not kill a service inside a Git operation. Case 47 moves a support
branch rather than changing the rollback target. These are reduced variants of
the requested incident categories. The separate recovery study interrupts a
multi-stage plan. None of the experiments establishes distributed atomicity.
