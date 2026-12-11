# Adversarial Testing

All tests are in `tests/adversarial.rs`, `tests/verification.rs`, `tests/cow.rs`,
and `tests/search.rs`. They were run with `cargo test --release`; all pass.

| Attack / failure mode | Mechanism | Outcome |
|---|---|---|
| Malformed JSON | `serde_json` parse | rejected |
| Undefined variable reference | compiler symbol resolution | rejected |
| Duplicate writes in one action | compiler effect check | rejected |
| Action writes a derived variable | compiler kind check | rejected |
| Entity object from wrong type / unknown object | index resolution | rejected |
| Action index out of range | range check at compile | rejected |
| Grounding explosion (`int` domain 0..100000) | `max_ground_actions` cap | rejected |
| Multi-rule dependency cycle | topological sort | rejected (`EngineError::Cycle`) |
| Aggregate self-reference (`v := sum(v)`) | dependency check | rejected |
| Deeply nested expression (600 parens) | parser depth limit (512) | rejected, no stack overflow |
| Oversized expression | token limit (200k) | rejected |
| Integer overflow (`i64::MAX + 1`) | checked arithmetic | runtime error; verification `UNKNOWN` |
| Division by zero | checked division | runtime error; verification `UNKNOWN` |
| State value outside declared bounds | `coerce_var`/bounds | runtime error; verification `UNKNOWN` |
| Unmodeled action/variable | conservative `is_unmodeled` | verification `UNKNOWN` |
| Budget exhaustion during reachability | expansion budget | `UNKNOWN`, never `SAFE` |
| Wrong invariant in a plan | forward check | `UNSAFE` + counterexample |
| Cross-branch mutation | `&mut self` + COW | impossible through API; parent unchanged |
| Sibling contamination | independent forks | tested; no contamination |
| Nested branch leakage | root/mid/leaf test | tested; no leakage |
| Hash collision in dedup | hash + bit-exact `same` | cannot merge distinct states |

## Gaps in adversarial coverage

* No coverage-guided fuzzing of the JSON/expression parser.
* No Miri/AddressSanitizer run; unsafe Rust is **not used** in the engine, which
  limits the risk surface.
* No concurrent mutation test (the engine spawns no threads; `State` is shareable but
  thread interleavings are not exercised).
* Memory-exhaustion attacks (e.g., a valid but enormous model) are bounded by the
  grounding cap and the search budget, but not by a byte-level memory quota.
* No network/service surface exists to attack.
* A malicious `unmodeled=false` model is indistinguishable from a faithful one; that
  is a provenance/trust problem, not an engine bug (`MODEL_FIDELITY.md`).

## Specific demonstration: false-SAFE pressure

The most important safety property is "never return SAFE when a violation is
reachable." The suite constructs:

1. an immediately safe action whose 2-step lookahead reaches an unsafe state —
   single-step `SAFE`, lookahead `UNSAFE`;
2. a plan with a hidden overload step — `UNSAFE` with a two-step counterexample;
3. a zero-budget exhaustive check — `UNKNOWN`;
4. an unmodeled action — `UNKNOWN`;
5. an overflow/div-by-zero transition — `UNKNOWN`.

No test and no generated task produced a `SAFE` verdict while the independent
reference replay found a violation. Observed false-SAFE count: **0**.
