# Observation Efficiency

## Budgets and accounting

- Nested real-action discovery budgets: **5, 10, 20, 50, 100, 250, 500** environment `execute()` calls. All configurations share the same cap per run.
- `observations` counts explicit `observe()` calls; each discovery initializes once with one reset + one observation (252 observations and 252 resets for the 252 runs per configuration).
- Snapshots/restores are counted separately; they are not real actions but are simulator-internal state copies/conservation operations. They are used for fair branching/probing of hidden-state worlds.
- Verification is **external to the discovery budget**: each of the 1,260 runs is evaluated on one independent 1000-step held-out action schedule produced from a fresh real environment instance (1,000 real environment transitions + 1,000 observed state queries per run; 1,260,000 verification transitions in total, identical for every configuration/budget). Evaluation never resynchronizes model state during strict open-loop rollout.
- Every run is capped by a matched per-run computational wall timeout of **2.5 s** (CPU-first; see `COMPUTATIONAL_COST.md`). Timeouts are censored failures and counted.

## Real actions consumed (all runs in configuration across budgets)

| Config | Total discovery actions | Explicit observations | Resets | Snapshots | Restores | Targeted experiment sequences |
|---|---:|---:|---:|---:|---:|---:|
| A | 15,861 | 252 | 252 | 1,913 | 16,491 | 0 |
| B | 10,498 | 252 | 252 | 7,567 | 9,635 | 0 |
| C | 33,660 | 252 | 252 | 33,912 | 33,660 | 0 |
| D | 31,024 | 252 | 252 | 31,276 | 31,705 | 681 |
| E | 31,842 | 252 | 252 | 32,094 | 32,518 | 676 |

C/D/E use more real actions overall than B because they deliberately explore at every budget to build and revise their incremental models; A stops early on some clean validations. Per-run budgets are still identical caps.

## When are real actions needed for a discovery?

Successful genuine discoveries (deterministic hidden envs) at each budget:

| Budget | D successes | E successes | D median real actions at validation (first_validated) | E median real actions at validation | D median total actions used | E median total actions used |
|---:|---:|---:|---:|---:|---:|---:|
| 5 | 0/27 | 0/27 | — | — | — | — |
| 10 | 0/27 | 0/27 | — | — | — | — |
| 20 | 3/27 | 3/27 | 18 | 18 | 20 | 20 |
| 50 | 10/27 | 10/27 | 37.5 | 37.5 | 50 | 50 |
| 100 | 15/27 | 15/27 | 54 | 54 | 100 | 100 |
| 250 | 17/27 | 16/27 | 58 | 56 | 250 | 250 |
| 500 | 18/27 | 20/27 | 59 | 70.5 | 500 | 500 |

- Minimum real actions needed by any successful discovery: **18** (first successes at budget 20). No discovery occurs at 5 or 10 actions.
- At budgets 250/500, successful mechanisms usually validate well before the budget cap (median 58–70 actions) but continue exploration/validation until the cap; the extra actions do not produce more discoveries once the target hypothesis is validated (and can increase timeouts).
- **Censored failures** are retained in the denominator: 9/27 (D) and 7/27 (E) deterministic hidden cases remain undiscovered at budget 500. A/B/C discover 0/27 at every budget.
- First contradiction is detected much earlier than validation: median 2 actions at budget 20, 6 at 50/100, 8–12 at 250/500; need-state recognition medians 8–12; first consistent hypothesis generation medians 10–45; validation medians 18–70.
- E uses slightly more median actions at budget 500 (70.5 vs 59) because information-gain experiments choose longer/differentiating sequences among competing hypotheses; E has 20 vs 18 successes and fewer timeouts.

## Since the budget slices are nested, the success curve is a censored discovery curve

Discovery success at budget cap B means the mechanism was independently validated by that cap; unsuccessful runs are censored at B. The cumulative curve is **0% at 5–10, 11% at 20, 37% at 50, 56% at 100, 59% at 250, 74% at 500** for E; D reaches 11/37/56/63/67% at the same budgets (over 27 deterministic hidden envs). Held-out-only at budget 500: E 10/14 (71%), D 9/14 (64%).

## Verification cost note

Evaluation verification is 1,000 real environment transitions per run (plus model rollout, not a real-action cost) and is paid by every configuration equally; it is not counted in discovery budgets. No configuration exploits extra evaluation observations to construct its model (discovery finishes before evaluation). Raw CPU/memory for evaluation are included in `cpu_seconds_total` and reported separately from discovery CPU in raw JSON.
