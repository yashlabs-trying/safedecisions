# Mini-SWE-Agent Comparison

## Status: UNTESTED / adapter not built

* Cloned `SWE-agent/mini-swe-agent` at `04d809c`, LICENSE.md.
* Inspected: minimal agent loop over local/docker environments, LiteLLM/OpenAI
  dependencies, coding/SWE task orientation.
* No adapter was written from our typed SQLite/Git action space to its bash/code tool
  interface. Installing its full dependency stack was not justified for a fair
  comparison.

No token, completion, or execution result is claimed.

## Why it is not a drop-in competitor

Mini-SWE-Agent is designed for repository code tasks and shell tools, not for a
constrained typed-action SQLite/Git plan with independent state verifiers. A fair
comparison would require giving both systems the same natural-language objective and
the same executable tools, then independently verifying final state.

## Required next experiment

* Run mini-swe-agent locally with DeepSeek Flash (same model/provider).
* Provide only the task environment and tools; no hidden plan.
* Use the same step/token/time budget as our hybrid.
* Independently verify final SQLite/Git state.
* Preserve provider failures separately from reasoning failures.

## Decision

**UNTESTED.** No claim of token or completion superiority over Mini-SWE-Agent.
