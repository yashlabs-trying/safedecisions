# Phase 5 Mini-SWE Comparison

## Status: STRONG-MODEL CONDITION BLOCKED

No `OPENCODE_API_KEY` or authorized provider credential is present in the environment.
DeepSeek V4.1 Flash Mini-SWE was therefore **not run**. Do not substitute the 0.5B
model and claim strong-agent results.

## Local control

Phase 4 ran Mini-SWE 2.4.6 with local Qwen2.5-0.5B on 13 Phase 4 SQLite tasks:

* 3/8 solvable solved;
* 45 model calls, 22,252 tokens, 1,079 s;
* 0 unsafe final states, 0 false positives;
* main failures: slot/ID grounding, FK ordering, migration semantics.

That evidence applies only to the Phase 4 SQLite suite. Phase 5's assignment tasks were
not run through Mini-SWE.

## Required next run

* Authorized DeepSeek preflight.
* Same 42 Phase 5 tasks and natural-language goals.
* Same environment access and permissions.
* Record model calls, tokens, reasoning tokens, cost, tool failures, provider errors.
* Independent final-state verification.
* Run a matched typed-action condition as a separate condition.

## Verdict

Strong-model Mini-SWE: **BLOCKED/UNTESTED**. No superiority claim in either direction.
