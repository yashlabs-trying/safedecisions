# Root Cause Analysis

## Empty/unparseable outputs

Phase 2/early Phase 3 DeepSeek runs used free-form content with a numbered action
prompt. 17/41 native and 17/46 verifier calls produced empty content or unparseable
output; reasoning tokens were often present while content was empty.

**Cause:** response-contract failure, not provider failure or truncation alone. The
model frequently spent the completion budget on `reasoning_content` and returned empty
`content`; the harness then counted an invalid action.

**Fix:** OpenCode Go supports `response_format: {"type":"json_object"}`. A calibration
call returned `{"action": 3}` with non-empty content. The shared adapter now:
* requests JSON mode,
* retries empty content,
* parses `{"action": n}` or a number,
* records prompt/completion/reasoning tokens and list cost.

**Result:** fixed-adapter 19-task run: native invalid **6** (was 17), verifier invalid
**0** (was 17). Some API errors/timeouts remained and are recorded separately.

## Multi-step ordering failures

DeepSeek still fails some `delete_order` tasks. Native search solves the same task with
a 2-action plan; failures are model decision/ordering, not missing actions or simulation
fidelity. The model sometimes deletes the parent before the child or exhausts rounds.

## Verification-caused losses

Fixed adapter, 20 dev tasks:
* native 16/20, verifier 15/20.
* Losses: one ordering task (API/decision), one unsupported trigger where the verifier
  correctly returns UNKNOWN rather than execute. This is a safety success, not a
  system defect.
* One Qwen win on `delete_order_3` was caused by a DeepSeek **API error**, not a model
  decision; it should not be attributed to simulation.

## State information sufficiency

The prompt includes current native projection, history, and the numbered palette.
DeepSeek can act on the visible state; failures are not explained by missing state
fields in the observed cases. The state representation was not shown to be a root
cause.

## Unsupported vs solvable scoring

Trigger tasks are `UNKNOWN` and are scored separately from solvable failures. Impossible
tasks (duplicate id, FK contradiction, protected policy) are independently verified as
unsolvable. Native search solves **22/22 solvable sealed tasks**; the 8 failures are 6
no-plan and 2 UNKNOWN.

## Conclusion

The dominant defects were **response-contract/interface**, **model multi-step
reasoning**, and **API errors**. No simulation prediction error or false SAFE was
observed.
