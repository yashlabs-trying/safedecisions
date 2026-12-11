# Adversarial Validation

## Core engine (retained from baseline, expanded)

| Attack | Result |
|---|---|
| Malformed JSON | rejected |
| Undefined references, wrong object types, duplicate effect writes | compile error |
| Dependency cycles, aggregate self-reference | compile error |
| Deep nesting (>512) / oversized expression | parse error, no stack overflow |
| Integer overflow / division by zero / bound violation | runtime error → verification UNKNOWN |
| Unmodeled action/variable | UNKNOWN |
| Search budget exhaustion | UNKNOWN, never SAFE |
| Cross-branch mutation / sibling contamination | impossible through API; COW tests |
| Hash collision in dedup | exact value comparison prevents false merge |
| Grounding explosion | `max_ground_actions` cap |

36 tests pass; 900k differential transitions; 0 mismatches; 0 false SAFE in tests and
tasks.

## Real-world layer (`scripts/adversarial_world.py`)

| Check | Result |
|---|---|
| Unsupported SQLite trigger | verification **UNKNOWN** (5 trigger tasks, 225 UNKNOWN transitions) |
| Disabled FK enforcement (`PRAGMA foreign_keys=OFF`) | model says UNSAFE; native delete succeeds → **divergence**. The model assumes FK=ON; a production importer must validate this. |
| Stale state (environment mutated behind the model) | model says UNSAFE; native action succeeds → **divergence**. Verification is only valid for the observed state; receipts/revalidation are required. |
| Unknown action label | rejected by the engine |

The two divergences are **environment-assumption failures**, not false SAFE verdicts:
the engine never approved a violating action under its stated model. They establish
concrete requirements for Phase 2 (assumption validation + state freshness).

## Fidelity-discovered defects

1. Core unary constant folding (`-1`, `!x`) — fixed, regression tests added.
2. SQLite slot-allocation adapter contract — clarified.
3. Git no-op merge precondition — fixed.
4. Git harness goal metadata — fixed.

All were found by native-oracle comparison, not by the simulator grading itself.

## Attacks not covered (documented gaps)

* Malicious/malformed SQLite schemas beyond the validated subset (rejected by
  `validate_schema`, but no fuzzing).
* Concurrent external modifications and transaction isolation races.
* Git concurrent operations, locks, submodules, binary files.
* Resource-exhaustion attacks beyond grounding/budget caps (no byte-level memory quota).
* Model drift/observation poisoning (no drift detection yet).
* Arbitrary SQL triggers or stored procedures (unsupported by construction).
