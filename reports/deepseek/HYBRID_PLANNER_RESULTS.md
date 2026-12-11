# Hybrid Planner Results

## Status: NOT RUN in this resumed experiment

The resumed protocol evaluated four conditions (Qwen native/sim, DeepSeek native/sim).
It did **not** run Condition E (DeepSeek translates the goal; SafeDecisions plans;
guard revalidates; native execution) or Condition F/G.

## Relevant prior evidence (Phase 2, Qwen)

* Deterministic BFS planner (structured goal): 16/19 tasks, 0 model tokens,
  60% fewer native operations than Qwen native.
* Qwen model conditions: 8/19.
* This shows the deterministic planner is strong on the frozen suite, but it is not a
  DeepSeek goal-translation result.

## Why it matters

Condition E is the most important untested hybrid: if a strong model can reliably
translate natural-language goals into Graph IR goals, deterministic planning may
dominate repeated reasoning. This experiment cannot answer that.

## Required next test

1. Natural-language objective (no structured goal supplied).
2. DeepSeek emits a structured goal + constraints.
3. Independent check of goal translation.
4. SafeDecisions BFS/UCS plan + verifier.
5. Receipt/guard revalidation + native execution.
6. Compare success, tokens, native ops, wall time to C/D and F.

No planner result is claimed for DeepSeek.
