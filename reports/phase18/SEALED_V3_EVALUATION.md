# Fresh Sealed V3 Evaluation

V3 manifest: `qualification_v3/benchmark_v3_manifest.json`, sha256 `0f8a2450ba962d4a6d309f5e9cbeea690f03447be6cd0fb53e8d662fc6f11f16`, 36 environments in six new families. Frozen in coordinator commit `53f6088` before combined candidate exposure; worker branches did not see V3.

## Phase17 baseline

- Exact 80-step completion: **14/36 (38.9%)**.
- By kind: poly_counter0/6, role_permissions6/6, token_bucket0/6, versioned_api6/6, priority_scheduler2/6, relational_asset (actual SQLite UNIQUE/trigger)0/6.
- Qualified accepted accuracy 99.44% at 66.67% coverage; silent error 0.56% over these correlated trajectories.
- This is fresh evidence of the same weaknesses: arithmetic/nonlinear, token/resource/delayed, and relational SQLite constraints fail; simple visible role/version mechanisms pass.

## Combined cvc5+Phase17 selector (18-env arithmetic/role/token subset)

- Baseline on the same 18: 6/18 exact80 (role6, poly0, token0).
- cvc5-only: poly 88.54%, token95.63%, role99.17% held-out; resolved0/6,0/6,4/6 respectively (synthesis-only no integration).
- Selector (Phase17 vs cvc5 chosen by independent 80-action validation accuracy): **7/18 exact80 (38.9%)**, mean accuracy poly88.54%, token96.25%, role100%; 5 token/cvc5 choices but only one exact (token v3-012 chose Phase17 exact).
- Improvement is modest and not 80% target; cvc5 did not solve poly/token exactly; role Phase17 was already exact and selector kept it. No Stitch memory integration on V3; no RALib bridge.
