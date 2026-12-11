# Action-Model Learning

## Experiment

`scripts/action_learning.py` collected 280 native SQLite transitions over four states
(initial, after a dept insert, after an emp delete, after an FK update) and all sampled
actions (70 per state). Train = states 0–1 (140), test = states 2–3 (140).

Compared:

* **D — deterministic importer** (schema → Graph IR; predicted via the engine).
* **C1 — simple unconditional differencing**: learn per action label a majority
  success flag and a before→after row delta, ignoring state guards; apply the delta to
  the test state.
* **C2 — conservative exact** `(state, action) → observed outcome`; unseen pair =
  UNKNOWN.

## Results (`reports/phase1/raw/action_learning.json`)

| Method | Coverage | Success accuracy on covered | State accuracy on successful predictions | Wrong success predictions |
|---|---:|---:|---:|---:|
| D deterministic importer | **100%** | **100%** | **100%** | **0** |
| C1 simple differencing | 100% | 91.4% | 100% | **12** |
| C2 conservative exact | **0%** | — | — | 0 |

Across all 280 transitions (train + test), the importer matched success **280/280**
and predicted next-state projections **65/65**.

## Interpretation

* Simple differencing has perfect coverage but **overgeneralises across states**: it
  predicts insert/delete success where the current FK/uniqueness state makes the
  action illegal (12 wrong successes). That is the dangerous direction (false SAFE).
* Conservative exact memorisation is safe but **useless**: no test state was seen
  during training, so coverage is zero.
* Deterministic extraction is strictly better for any schema we can read: 100%
  accuracy, 100% coverage, zero learned parameters, and it generalises to unseen
  parameter values and tasks.

## Decision: DEFER / REMOVE FROM PRODUCT

No learned action model is retained in the engine. The experiment script is kept only
as reproducible evidence; it is not linked, invoked, or required by the Rust system.
Reasons:

1. It is dominated by the deterministic importer on the selected domains.
2. It adds a new assumption surface (classical determinism, complete observation) and
   a failure mode (unsafe over-generalisation) with no measured benefit.
3. It does not satisfy SAM's formal assumptions in this setting, so its guarantees
   cannot be claimed.

Phase 2 should revisit learning only for domains where no authoritative schema exists,
and only with conservative UNKNOWN/guard semantics plus held-out falsification.
