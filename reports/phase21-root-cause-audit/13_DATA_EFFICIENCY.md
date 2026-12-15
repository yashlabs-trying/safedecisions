# 13 — Data Efficiency Audit

## Verified discovery curve and censored failures (original 36 envs; deterministic hidden /27)

| Budget | D genuine80 | E genuine80 | E strict1000 | E construction success /36 | E targeted exp. median for successes | E real actions at validation median (min–max) | E hypothesis checks median | E working revisions median |
|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 5 | 0 | 0 | 0 | 1 | — | — | — | — |
| 10 | 0 | 0 | 0 | 1 | — | — | — | — |
| 20 | 3 | 3 | 1 | 5 | 3 | 18 (18–20) | 409 | 6 |
| 50 | 10 | 10 | 6 | 15 | 4 | 37.5 (35–49) | 410 | 7 |
| 100 | 15 | 15 | 9 | 20 | 4 | 54 (52–86) | 408 | 7 |
| 250 | 17 | 16 | 10 | 21 | 4 | 56 (52–167) | 409 | 7 |
| 500 | 18 | **20** | **13** | **25** | 6 | 70.5 (52–442) | 615 | 8 |

All unsuccessful runs (including timeouts/errors) are included in budget denominators; at budget500 E censored deterministic hidden = 7 (plus 3 stochastic and 1 control boundary); D censored = 9. At budget5/10 E construction success1/36 is a control, not hidden discovery. Seeds identical across configs/budgets; budgets are real `execute()` action caps.

## Observations / verification accounting

- Each discovery uses 1 reset + 1 explicit observation; action outcomes counted as actions. Snapshots/restores are internal bookkeeping counted separately. Discovery actions ≤ budget; actual means by E budget: from raw (e.g., at budget500 successful median validation at70.5 actions, but most runs continue to 500; total actions sum config E 31,842 across all 252 runs).
- Evaluation verification is separate: one independent 1000-step action schedule per run (fresh real world), 1,260,000 verification transitions across 1,260 original runs; identical for every config/budget. No feedback into discovery.
- Budget 5–10: zero genuine discovery across all 1,080+ hidden-budget runs (27×2×2? across all configs); detection/partial rules exist but no complete hidden mechanism. First useful contradictions begin at median 2–10 actions; first consistent hypotheses at warmup 10–45; validation 18–70.

## When does additional observation improve generalization?

- From 20→50 actions, discovery triples 3→10; 50→100 adds5; 100→250 adds1–3; 250→500 adds1–4 (D/E). Diminishing returns after 100 on original benchmark: extra 400 actions yield only 4–5 more discoveries while median success validation already at54/56 actions. At budget500 many successful mechanisms validated by ~59–70 actions; continuing to 500 adds little and causes some timeouts.
- Errors at budget500 are mostly not observation-count-limited in the simple sense: full-state/oracle interventions (A/B) with same 500-action budget still cap at24–25/27, and 30 s computation retries do not solve balance/mode_router; the bottleneck is experiment choice/validation/effect synthesis, not merely amount of data. However, monotonic counters need informative branch experiments (same data count but different history diversity) to trigger need-state.
- Real-data efficiency ranking: B uses fewest actions (10,498 total), A 15,861, C 33,660, D31,024, E31,842. B stops early after clean validation; D/E spend full budgets on exploration/experiments. E's extra actions vs D (818 total) buy +2 genuine@500/+1 strict1000 but cost CPU.
- Sealed benchmark: E budget100/250/500 genuine hidden 6/8/9 of 23; additional actions from100→500 add only 3 discoveries, and held-out success 3/12 at500; budget alone does not generalize. Confirms limited-data learning is real for library-covered mechanisms but not sufficient for unseen/compositional mechanisms.
