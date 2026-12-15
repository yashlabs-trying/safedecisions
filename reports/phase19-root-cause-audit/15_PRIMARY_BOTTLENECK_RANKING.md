# 15 — Primary Bottleneck Ranking

| Rank | Bottleneck | Evidence | Share/scope | Confidence |
|---:|---|---|---|---|
| 1 | **Predictive/latent state representation** | hidden 0/20 two-trajectory; exposed full latent 15/20; history k fails/timeouts; visible informative contradictory | hidden 20/?? of failures dominates that category; hidden_counter wrong at all budgets; likely core for partially observed/dynamic mechanisms | Very high |
| 2 | **Rule/hypothesis class + joint search/selection** | mod/coupled UNKNOWN with 1800 informative exposed obs; entity 58.8%; hidden exposed 5 residual; cvc5 exact set 0/5; spurious sparse SUPPORTED | mod/coupled/entity and residual exposed failures; not just budget | High |
| 3 | **Closed-loop exploration/observation coverage** | sqlite/threshold/delayed reach 100% with informative or budget1000; first-error state-action unobserved 0 for 6 kinds; budget trends | thresholds/sqlite/delayed and system-level failure categories | High |
| 4 | **Verification/certification contract** | mutation false SAFE; RL admits wrong without verifier; stale id/evidence/metadata | does not cause 0/20 itself but makes failures dangerous; must be fixed for trust | Very high (separate axis) |
| 5 | **Drift/version tracking plus memory** | trigger_rebind fails first error after step8/61/74/474; memory prototype only efficiency; changed envs fail | dynamic subset and repeated-discovery efficiency, not dominant 0/20 cause | Medium-high |
| 6 | **Execution/simulation core** | exact GraphIR 8/8x1000/1000; Rust68/68; deterministic learned translation errors inherited | not bottleneck for representable rules | Very high (ruled low) |

## Controlled comparison summary

- Representability: exact specs succeed 8/8 at 1000 steps, so not a Rust/GraphIR limitation for structured deterministic mechanisms.
- Learnability: works when observations include the causal state/config and grammar covers rules (sqlite, threshold, delayed 100% informative); fails under hidden state or out-of-class rules (mod/coupled) even with abundant data.
- Error propagation: long-horizon failures reduce to local wrong rules/states, not accumulated numeric chaos; exact representation avoids it.
- Memory: speeds repeated/similar tasks dramatically; does not fix novel mechanism discovery.
