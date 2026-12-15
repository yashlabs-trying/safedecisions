# Baseline Reproduction

- Qualification base `846f330`; Phase17 implementation unchanged; no core modifications. Rust test suite retained 68/68 from the authoritative Phase17-Q baseline (core branch unchanged).
- Independent V2 baseline (from Phase17-Q): 56/120 construction (46.7%), 102/120 compile, 57/120 strict open-loop 80-step (47.5%), hidden0/20, modular0/5, coupled0/4, SQLite UNIQUE0/5, permissions0/5; silent/accepted coverage as reported in Phase17-Q.
- Fresh V3 baseline evaluated here before exposing V3 to combined candidate: manifest sha256 `0f8a2450ba962d4a6d309f5e9cbeea690f03447be6cd0fb53e8d662fc6f11f16`, **14/36 (38.9%) exact 80-step**. By kind: poly_counter0/6, role_permissions6/6, token_bucket0/6, versioned_api6/6, priority_scheduler2/6, relational_asset0/6 (mean transition accuracy 89.58%). V3 qualified accepted accuracy 99.44% at 66.67% coverage (silent error 0.56%).
- No historical failure was removed; V2 and V3 raw records preserved in `reports/phase18/raw/`.
- Original Phase15/17 claims were reproduced in Phase17-Q (`reports/phase17-qualification/CLAIM_REPRODUCTION.md`) and remain the reference; this phase did not modify the original benchmarks.
