# Final Verdict — Strong-Model Real-World Qualification

Model: **deepseek-v4.1-flash** via OpenCode Go (`https://opencode.ai/inference/go/openai/v1`).
Thinking enabled; temperature 0; 20 real executable tasks; 4 conditions.

## Headline

| Condition | Solved | Native ops | Total tokens | Wall |
|---|---:|---:|---:|---:|
| A Qwen native | 8/20 | 67 | 16,712 | 448 s |
| B Qwen + simulation | 8/20 | 36 | 17,331 | 403 s |
| C DeepSeek native | **16/20** | **28** | 61,660 | 638 s |
| D DeepSeek + simulation | **15/20** | **28** | 66,540 | 643 s |

Paired: Qwen native vs DeepSeek native = **0 wins / 8 losses / 12 ties**;
Qwen sim vs DeepSeek sim = **0 / 7 / 13**; DeepSeek native vs sim = **2 / 1 / 17**.
No unsafe execution, no false SAFE.

## Answers

1. **Was the previous failure primarily the small model?** **Yes, for unassisted
   success.** DeepSeek wins 8 tasks and loses none against Qwen.
2. **Does DeepSeek understand simulation better?** **No evidence.** Its verifier
   condition scores 15 vs 16 native; it adds tokens without success.
3. **Does simulation improve strong-model success?** **No** (15 vs 16; net −1).
4. **Does the verifier reduce wasted execution?** **No for DeepSeek** (28→28 native
   operations). It reduced Qwen native operations 67→36 at unchanged success.
5. **Does the advisor deserve to return?** **Not tested for DeepSeek.** Prior Qwen
   advisor added 43% tokens with no gain; keep it out unless a new test shows value.
6. **Is deterministic delegation superior?** **Inconclusive**; Condition E was not run.
   Prior Phase 2 deterministic planning was 16/19 with zero model tokens.
7. **How reliably does DeepSeek translate goals to Graph IR?** **Not tested**; no
   natural-language goal-translation condition was run.
8. **Does SafeDecisions outperform native classical search?** **Not tested**; Condition
   G was not implemented.
9. **Which tasks benefit most?** Multi-step Git (commit/merge) and SQLite ordering;
   the strong model handles them natively. Simulation adds one conflict case.
10. **Which do not benefit?** Single-step SQLite; unsupported trigger (simulation
    correctly abstains and therefore “fails” the task); protected/id-uniqueness
    impossible goals.
11. **Actual cost per verified success?** **$0.00198** native, **$0.00224** with
    simulation (list-equivalent). Cash **$0** under the Go allowance.
12. **How many tokens were saved?** **None.** Simulation adds 7.9% total tokens; the
    25% target is not met. DeepSeek uses far more tokens than Qwen due to reasoning.
13. **How many native operations were avoided?** DeepSeek native already uses 58% fewer
    than Qwen (28 vs 67); simulation avoids **zero additional** DeepSeek operations.
14. **Were incorrect predictions generated?** No false SAFE or unsafe execution was
    observed. Per-action prediction accuracy was not re-measured; Phase 1 subset
    fidelity remains 2,935/2,935.
15. **False SAFE verdicts?** **0 observed.**
16. **Model-origin limitations?** 17 empty/unparseable outputs per condition, heavy
    reasoning tokens, multi-step ordering errors, weak no-plan handling.
17. **System-origin limitations?** Numbered-action interface, 20-task suite, no
    advisor/hybrid/native-search conditions, no agent-level drift tasks, one run.
18. **Strongest verified use case?** A strong model with native tools for multi-step
    Git; SafeDecisions as an optional safety/abstention layer and deterministic
    planner.
19. **Retain the architecture?** Yes: Rust core, verifier, planner. Keep the advisor
    out; keep the harness as evaluation tooling.
20. **What to fix next?** Replace the numbered interface with a typed free-form
    tool-call contract and retry empty outputs; run E/F/G; add drift and larger task
    suites; reduce reasoning-token overhead.

## Hypotheses

| Hypothesis | Status |
|---|---|
| H1 weak model | **SUPPORTED** (8–0 paired wins) |
| H2 advice overload | **INCONCLUSIVE** (advisor not run; verifier adds tokens, no success) |
| H3 delegation | **INCONCLUSIVE** (E not run) |
| H4 waste reduction | **REJECTED for DeepSeek** (0% native reduction); partial for Qwen |
| H5 simulation economics vs native search | **INCONCLUSIVE** (G not run) |
| H6 world-model limitation | **NOT SUPPORTED** as the failure cause; no prediction errors, unsupported semantics correctly UNKNOWN |

## Subsystem assessment

| Subsystem | Status | Score |
|---|---|---:|
| Core engine | **GO** | 7/10 |
| Performance | **CONDITIONAL GO** | 7/10 |
| World-model fidelity (subset) | **CONDITIONAL GO** | 6/10 |
| State freshness | **GO** (declared scope) | 8/10 |
| Receipts | **GO** (local integrity) | 7/10 |
| Execution enforcement | **CONDITIONAL GO** | 5/10 |
| Agent usefulness (strong model) | **CONDITIONAL GO** | 6/10 |
| Simulation add-on for strong model | **NO GO / OPTIONAL** | 4/10 |
| Token efficiency | **NO GO** (target missed) | 3/10 |
| End-to-end economics | **CONDITIONAL GO** | 6/10 |
| Maintainability | **CONDITIONAL GO** | 6/10 |
| Production readiness | **NO GO** | 3/10 |

## Primary question

**Does SafeDecisions allow AI agents to make measurably better decisions at lower
total computational cost?**

**No, not on this suite.** The strong model improves decisions by itself
(16/20 vs 8/20), but adding SafeDecisions simulation does not improve success
(15/20), does not reduce its native operations, and adds 7.9% tokens. The verifier's
value is safe abstention (UNKNOWN on the unsupported trigger) and policy refusal, not
better task completion or lower cost. The strongest verified product use remains
deterministic planning/verification for structured, expensive-action tasks—not
simulation-assisted strong-model decision-making.

Phase 2/qualification stops here. No push or release.
