# Data and Computational Cost

## Experimental budgets and actual actions

- Matched real-action budgets: 20, 50, 100, 250, 500; A/B use full budget for construction; C–F reserve 20% for post-construction verification (B=20 reserve0; B=50 reserve10; 100→20; 250→50; 500→100). Verification stage may use unused construction budget too.
- All runs remain within action cap; unsuccessful/timeout runs counted. Actual discovery actions per run logged; mean/median by config/budget in raw summaries.
- Unsuccessful runs are retained (censored at budget/timeout); fresh budget curves show success saturates: B grows 3→10→14→14→14 over budgets20→500 hidden/26; A 2→9→11→11→12; verification C–F often peaks at250 and drops at500 due reserve/abstention/rollout integration. Additional observations beyond100–250 improve little on fresh; budget alone is not the limiting factor.

## Real observations vs verification cost

- Each discovery engine uses 1 reset + 1 explicit observation; action outcomes counted as actions.
- Reserved verification actions at budget500: up to ~100 actions/env for C–F; actual verification stage actions logged (e.g., C/D/E/F ~2,842–3,147 total across 36 envs; ~80–90/env). Evaluation verification separate: one 1000-step independent real schedule per run (2,940,000 verification transitions across 2,940 runs, equal per config); no feedback during discovery.
- Adaptive deep search performs cheap simulated BFS/product-state checks (max observed depth9 historical/15 sealed/fresh); no LLM/GPU; search bounded states6000/depth32. Most CPU cost is still candidate model fitting/synthesis, not BFS.

## CPU/wall (actual recorded)

| Suite | Runs | Elapsed recorded | Notes |
|---|---:|---:|---|
| Historical | 1,080 | 400 s | sequential |
| Sealed | 960 | 1,210 s | run concurrently with fresh; recorded per-suite wall includes contention; CPU totals reflect |
| Fresh | 900 | 1,172 s | run concurrently with sealed |
| Ablations | 216 | 132 s | historical budget500 |
| Total | 3,156 | ~2,914 s (~48.6 min) sequential-equivalent | within 60-min target post-freeze; implementation time separate (not timer-instrumented) |

Budget-500 total CPU per suite/config (seconds, records include evaluation/model rollout):
- Historical: A22.4, B36.1, C18.7, D23.8, E33.2, F26.0 (36 envs each; B original fit slower/timeouts; C/D faster with fast-fit/cache).
- Sealed: A276.7, B662.7, C20.5, D23.6, E37.5, F23.0 (B slow due frozen original fit on hard candidates; timeout/concurrency; C–F fast-fit much cheaper but lower accuracy).
- Fresh: A55.4, B432.7, C51.0, D62.8, E83.9, F68.5 (same pattern; B slow original fit; C–F faster).
No GPU; peak process memory ~56 MB; max 16 GB constraint far satisfied. No production/Rust changes.

## Ablation cost (historical budget500)

BS20.6s, BR15.4, BX49.7, BA15.4, BU16.8, BI13.6. Relationship verification BX ~3× CPU of adaptive/rule for no decisive gain; invariant BI cheapest but no benefit; state/adaptive/rule/cert moderate. B main historical36s due original fit vs C-F fast fit; engineering optimizing candidate fit is high leverage (~2× speed) and should be standardized if adoption.

## Efficiency assessment

- **KeyError bug fix** eliminated 12/27/14 KeyErrors in B–F; timeouts remain (B 3/3/3, C1/2/3, D1/2/2, E0/1/2, F0/3/4 across historical/sealed/fresh at all budgets; at B500 fewer).
- **Verification overhead:** fixed 20% reserve lowers fresh construction/hidden discovery; adaptive verification overhead would reduce cost on easy/consistent models. Rule verification adds ~1.9–2.4k actions suite budget500; adaptive BFS cheap; invariant no gain; relationship expensive.
- **Data efficiency:** B reaches fresh 12/26 hidden by budget100 and14 by250; C–F verification doesn't improve fresh budget curve over B. Historical B reaches14/27 at50 vs A10; hidden discovery timeline improved by bug fix. Verification mainly improves persistence/correctness of already discovered proxies, not fresh data efficiency.
- **Overall:** Phase22 is CPU-feasible within target and memory-light, but does not demonstrate ≥3× end-to-end computational savings vs Phase21; performance varied with original-fit slowness, and E/F verification/abstention adds cost without fresh accuracy gain.
