# Failure Atlas
## Mechanism-level failures (best fresh config B at B100; A baseline comparable unless noted)
- **Hidden FSM (0/5 all configs):** alpha/beta transitions form a non-cyclic arbitrary mode map; no general finite-state induction/automaton learner exists. G/F sometimes adopt small bool/counter compositions as wrong proxies; strict rollout fails. Primary attribution: missing representation/hypothesis family; validation false-positive secondary.
- **Coupled counters (0/5 all):** two interacting hidden integer variables with cap/threshold coupling; no two-counter dependency/graph representation or initial-state combination; high hallucination (~81–90%).
- **Permissions (0/5 hidden all):** owner/admin conditional transitions (promote only if owner, write if owner or admin) require conditional guarded boolean updates; library lacks guarded two-flag mechanism. Failure at representation/hypothesis grammar.
- **Flag-counter (0/5):** conditional increment only when flag true; existing `flag_counter` increments unconditionally and counter families cannot express guarded latent updates. Full-state oracle raises accuracy to 100%, confirming representation/guard gap.
- **Queue/retry (0/5):** queue capacity + pending/retry timer + delayed consequence; no queue+delay composition; G/F adopted proxy compositions on some variants but strict fails.
- **Two independent counters (0/5):** multi-hidden-counter composition with shared threshold/reset; no matching composition achieved; representation/search gap.
- **Delayed pulse / countdown / counter gate / mod / rare threshold:** partial successes (B: 1/5, 1/5, 3/5, 2/5, 1/5; C mod 3/5). Failures split between initial hidden values not enumerated (pending/timer initial true/nonzero), threshold caps outside library (K5/6/8), synthesis timeouts at high budget and wrong proxies validated early.
- **Counter bonus / misleading offset / composed_cf:** conditional effects can be synthesized with C/E (some variants recovered at some budgets), but aggregate success is low due candidate selection/validation order and initial-value ambiguity. C solved counter_bonus v0 at budget 250 but not all variants at B100; E/F/G had inconsistent mappings and proxy acceptance.
- **Observable controls:** construction 17/20; failures are obs_delay_visible (2/5), obs_counter (1/5); false latent invention 0/20. Hidden success is not counted for controls.
- **Stochastic/ambiguous Level5 (0/5 strict hidden; no hidden):** deterministic models cannot predict random try action; all configs have zero false-SAFE 5/5 because they do not emit risky accepted predictions, but whole-model refusal 0/5 and coverage ~68.6%; no calibrated probabilistic/UNKNOWN model. Ambiguity is handled by selective abstention, not proper probabilistic prediction.

## Validation / search failures
- **Validated false positives:** validated-latent-used count far exceeds genuine complete80 (A 33→9, B 38→12, C 36→8, D 33→4, E 45→5, F–I 45→6). Fresh sequence validation accepts behaviorally wrong latent models that fail the independent 1000-step schedule. D/E validation worsened precision (11–13%) despite active experiments; experiment selection overfits current candidate pool/visible difference.
- **Search starvation/deferral:** only 22–29 of 39 structurally representable hidden envs had matching-family templates attempted within budget; pool diversity cap (18 candidates, ≤3/family) and deferred candidates prevented many mechanisms from being tested. G composition added thousands of proposals but adopted only 8, mostly non-generalizing proxies.
- **Synthesis cost/timeouts:** C/E/F/G/H/I at staged budget 500 hit timeouts (C3, E4, F/G/H/I6 vs A/B1), largely in conditional synthesis/refinement on wide hypotheses; this trades construction/hallucination improvements for failures to finish. In main B100 (budget100), 0 timeouts/errors across 900 runs.
- **Uncertainty/certificates:** H/I reduce coverage to 76.5% and hallucination to 26.4% but do not increase strict success; certificate content binding detects mutation/tamper (Phase23 finding retained) but does not validate semantic correctness; no independent verifier.

## Root-cause ordering
1. Missing generic representations for multi-variable guarded/coupled/FSM/queue mechanisms (Level4/5 and several Level3).
2. Unsound/incomplete validation admitting wrong proxies (main source of gap between validated latent count and genuine recovery).
3. Hypothesis search/selection starvation and costly synthesis (timeouts/limited budget), plus weak initial-value handling.
4. No calibrated stochastic/UNKNOWN model; selective abstention helps safety cases but hurts coverage.
5. Persistent memory lifecycle works but transfer priors are too weak/coarse to change outcomes.
