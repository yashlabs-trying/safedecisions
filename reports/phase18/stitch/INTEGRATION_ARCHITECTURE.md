# Stitch Experimental Integration Architecture

Two-memory layer implemented in `research/stitch/experiments/two_memory.py`:
- **Permanent mechanism memory:** JSON records keyed by exact environment signature and normalized operation/observation schema; each stores learned rule JSON, validation scope, model reference, uses/invalidations; experimental persistence uses Python pickle for executable model (production gap: no safe deserializer for `to_rule_json`).
- **Adaptive memory:** per-run cold discoveries/candidates; new rules are promoted only after an independent `audit_adapter` adversarial probe budget passes.
- **Persistent current world state:** simulation state remains a separate model initial/state tuple; memory stores behavior rules, not current values.
- **Promotion lifecycle:** cold discovery → audit probes → permanent store; on a new environment, candidate retrieval by schema → adversarial audit → reuse if no counterexample; otherwise reject/stale and cold-discover, updating memory.
- **Stitch abstraction:** upstream `compress` run on S-expression program corpus derived from learned precondition/effect ASTs; inventions and compression measured; not yet used to alter candidate search/observation reduction because semantic translation/validation is missing.

No LLM; no production code modified; Rust native core untouched.
