# Goal Translation Report

## Status: NOT IMPLEMENTED / UNTESTED

No natural-language-to-Graph-IR translator was built or evaluated in Phase 4. The
30 tasks used frozen structured goals from the existing IR. Therefore:

* Goal translation accuracy is not measured.
* Condition G (planner + DeepSeek translation) is UNTESTED.
* No claim is made about unfamiliar objectives.

## Minimal design (not implemented)

1. Deterministic template matching for known engineering families.
2. One bounded LLM call only when the objective is unfamiliar.
3. Validate the candidate goal against declared variables/actions/constraints.
4. Reject invented operations/effects and contradictory goals.
5. Plan with deterministic BFS/UCS, verify, execute, and independently verify outcome.

## Why it matters

Phase 3 showed deterministic planning solves all solvable structured tasks at zero
model tokens. The missing capability is translating an unfamiliar objective into that
structure. This is the most important untested part of the product hypothesis.

## Decision

**NO GO / BLOCKED** for Phase 4. Implement in a future phase with a frozen translation
test set and independent goal-validity checks.
