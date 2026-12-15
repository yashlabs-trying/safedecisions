# API V1 Qualification

## Declared supported scope

Phase 17's demonstrated reliable scope is narrow: **flat, fully observed deterministic typed state vectors, stationary compact rule families expressible by bounded affine/Boolean/comparison/conditional AST templates, with finite grounded actions and small state complexity (roughly ≤4–6 independent state variables; larger/multi-entity/coupled often timeout or overfit), no hidden latent state, no stochasticity, no modulo/nonlinear self-operations, no relational constraints.** Within the most grammar-compatible "familiar/unfamiliar composition" V2 subset, resynced success is familiar 11/20 + composition 12/20 = 23/40 (57.5%); strict open-loop 13/20+13/20=26/40 (65%). Only a narrower hand-picked subset (dep_chain/resource_gate/cascade/etc) reaches high reliability.

## Release criteria table (see MASTER for full)

- Mandatory LLM calls: **0 — PASS**.
- Automatic construction unseen within declared support scope 80%+: overall V2 56/120 (46.7%) **FAIL**; narrow flat-visible categories familiar+composition 23/40 (57.5%) also **FAIL** at 80% target; subfamilies individually can pass but broad scope fails.
- Simulation horizon 80 consecutive steps: complete open-loop 57/120 (47.5%) overall; 52/56 (92.9%) among models that passed resynced validation; target 95% not met even conditionally on successes (92.9% with n=56; Wilson wide).
- Individual transition accuracy 99.95%+: raw open-loop mean 73.9%; resynced 83.2%; qualified 88.6% open-loop / 96.0% resynced; **FAIL**. Sample size (120 envs, correlated trajectories) cannot substantiate 99.95% rare exit anyway.
- Complete 80-step trajectory accuracy 95%+: 47.5% all requested; 92.9% conditional successes; **FAIL**.
- Silent hallucination <0.1%: resynced qualified 4.0% at 81.4% coverage; open-loop qualified 11.4% at 80.9%; hidden accepted 16.8%; **FAIL**, not just insufficient sample.
- Useful prediction coverage 90%+: 81.4% resynced / 80.9% open-loop; **FAIL** (hidden coverage high but wrong; refusal/blanket tradeoff).
- End-to-end cost reduction ≥3×: workload-dependent; real software amortized 20×/63× after 38/274 trajectories; simple in-memory no gain; no general target workload proof; **PARTIAL/FAIL**.
- Invalid adapter detection 95%+: original 30/30 active; independent observable 16/16 active, 15/16 (93.8%) overall incl unobservable; conformance/random far lower; **CONDITIONAL/PASS on active observable scope**; unobservable undetectable.
- Automatic knowledge accumulation demonstrated: **FAIL/ABSENT** (no memory API; curriculum no improvement).
- Core correctness regression none: **PASS** 68/68 Rust tests, core untouched.

## Confidence qualification

- Construction success 56/120: 95% Wilson 38.0–55.6% (environment independent; clusters over multiple transitions not used as independent n).
- 80-step same figures cluster at environment level; transition rows are strongly correlated; no rare <0.1% claim can be supported by zero errors at n<3000 independent environments. We report both environment counts and transition counts with this caveat.
- Differences between test modes black/grey/white are zero (identical), so white-box cannot rescue current results.

**API V1 verdict: NO GO.** Conditional research scope only; next phase must add hidden-state/richer rule representation, independent verification/uncertainty coverage, persistent memory, and performance fixes before re-qualification.
