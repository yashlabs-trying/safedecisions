# 14 — Hypothesis Search Complexity and Unnecessary Work

## Cost structure (frozen Phase21, original benchmark)

| Config | Hypothesis attempts total (252 runs) | Incorrect eliminated total | Candidate model constructions | Targeted experiments | Working revisions | CPU total |
|---|---:|---:|---:|---:|---:|---:|
| A/B | 0 | 0 | 0 | 0 | 0 | 39.8/20.7 s |
| C | 0 | 0 | 0 | 0 | 2,420 | 18.6 s |
| D | 77,469 | 68,723 | 3,077 | 681 | 1,866 | 57.9 s |
| E | 78,722 | 69,949 | 3,070 | 676 | 1,902 | 73.7 s |

At budget500: D 20,337 hypothesis checks, 19,349 incorrect eliminations, 183 targeted experiments, 758 candidate model constructions, 341 working revisions; E 22,000, 20,978, 192, 788, 380. Successful-cost medians at budget500: D 410 hyp / 6 exp / 27.5 candidate models / 8 revisions; E 615 / 6 / 31.5 / 8. Budget20–100: ~408–410 hypothesis checks, 3–6 targeted experiments, 7–8 revisions.

## Where CPU is actually spent

- **Dominant cost:** candidate model synthesis/refit on consistent candidates, especially repeated `_refit_candidates` across experiments (median ~27–32 constructions per successful budget500 run; max 74; total 3,070 across 252 E runs). Phase17 `synthesize_expression` decision-tree calls on inconsistent/wrong hypotheses and repeated evidence sets dominate wall time; 10 two-second-cap timeouts and large variance (mode_router/balance/prev repeat) confirm.
- **Hypothesis logical consistency checks are cheap:** ~77k checks across all runs; tens of milliseconds scale; not primary CPU.
- **Repeated historical replay:** `_hypothesis_consistent` recomputes latent values for all nodes per hypothesis; cheap for ≤500 nodes but repeated dedup/consistent scans per evidence update; deferred candidates carry stale maps (bug).
- **Duplicated hypotheses/equivalences:** 140/408/864 candidates for 2/3/4 actions; many are behaviorally equivalent (e.g., same update different initial infeasible values, counters with cap variants, mode K with reset options, delays with clear None/action), and many consistent ones deferred. Only 4 consistent models fitted per batch; good pruning concept, but multiple refits of same candidates across evidence additions are redundant.
- **Unnecessary model revisions:** incremental visible-only `_refit_dirty_actions` refits action rules when predictions mismatch; C total working revisions 2,420 vs near-zero benefit. In D/E, latent candidate adoption/rollback and repeated refits produce 1,866/1,902 revisions; many are redundant re-synthesis of unchanged rules.
- **Ineffective experiments:** E's info-gain vs D differs only when >1 candidate survives; at budgets≤100 behavior is identical because pool often has one candidate before validation or candidate signatures collapse under short cache; E spends extra CPU without consistent benefit (D better at250; E better at500). Generic probe cache limited to length4 causes validation experiments that cannot distinguish 6–8 action proxies.

## Smallest high-impact optimizations

1. **Recompute/cache latent maps per node once per hypothesis, update incrementally for new nodes; fix deferred stale maps** (removes 24 KeyError failures; diagnostic fixed wrapper raises E/D genuine80 22/27 and strict1000 15/27).
2. **Lazy candidate synthesis + signature caching:** fit only simplest consistent hypothesis first (D); cache observed-effect/precondition fit per action/evidence version; invalidate only affected action when adding evidence; do not refit all pool candidates on each experiment. Could cut candidate model constructions/revisions substantially without correctness loss.
3. **Replace full decision-tree fallback for observed effects with targeted generic templates** (conditional arithmetic/clamp) and cache; avoid expensive failed synthesis; Experiment E fixed mode_router.
4. **Deduplicate/equivalence-prune hypothesis library before consistency checks** using behavioral signatures on a small state set; many families/initial values inconsistent fast already, but candidate ordering could place likely families earlier and avoid hundreds of checks.
5. **Longer adaptive probe sequences** (beyond4) should be generated for validation, not indiscriminately; this raises correctness more than raw compute. Current max_len4 is the key algorithmic inefficiency for proxy discrimination.

Unnecessary work is significant but secondary: fixing crashes/compute improves 2–4 cases; better validation/experiments is required for the larger gap. No GPU/memory issue (peak ~56 MB); CPU-first feasible.
