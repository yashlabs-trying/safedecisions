# Structured goals

`scripts/phase8_contract.py::translate` binds a request to a trusted local fixture,
validates version, domain, target, preservation, cost objective and permitted
actions and emits a Rust domain with goal predicates, entities, dependencies and
execution requirements. Null allow means the fixture palette. Empty means no actions.
The client must still enforce final checks. This is a fixture API, not arbitrary
natural language or a general execution authorization.

Run `python3 scripts/phase8_contract.py`. Across five domains the ten accepted
translations had the expected goal fields and values. Thirty invalid requests were
rejected before solving. Median accepted translation time including state read was
0.486 ms. See `raw/translation.json`. Model translation is UNTESTED.
