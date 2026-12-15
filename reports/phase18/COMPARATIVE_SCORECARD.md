# Comparative Scorecard

All values are absolute, matched where possible. Dash = NOT TESTED/BLOCKED, do not read as zero performance.

| Metric | Phase17 baseline | RALib | cvc5 | Stitch |
|---|---:|---|---|---|
| V2 unfamiliar construction | 56/120 (46.7%) | NOT TESTED; V2 hidden bridge BLOCKED; 0/20 hidden resolved | V2 failure subset: mod1/5, coupled0/4, permissions1/5, sqlite0/5 fully resolved; no full V2 construction | NOT TESTED on V2 |
| V2 strict open-loop 80 | 57/120 (47.5%) | NOT TESTED | NOT TESTED end-to-end; per-function synthesis only | NOT TESTED on V2; curriculum complete56/60 with memory |
| Hidden state | 0/20 | 0/20 V2; native finite hidden-register padlock states 4/5/7/9, owned-resource3 | n/a | n/a |
| Modular arithmetic | 0/5 | n/a | 1/5 resolved; mean accuracy 37.0% base→97.75% expanded | n/a |
| Coupled counters | 0/4 | n/a | 0/4 resolved;84.06% mean | n/a |
| SQLite UNIQUE | 0/5 | n/a | 0/5 resolved;84.5% mean | n/a |
| Multi-entity permissions | 0/5 | n/a | 1/5 resolved;95.25% mean | n/a |
| Silent hallucination / coverage | Phase17-Q: 4.0% resync@81.4%; 11.4% open-loop@80.9% | NOT INTEGRATED | no fidelity claim; property verification only | no fidelity improvement; validation probes |
| Observation efficiency | baseline construction ~hundreds actions | NOT MEASURED | no observation learning loop beyond synthesis data | curriculum discovery 89.5→9.9 actions mean with memory (~9×), wall4.86→0.095s (~51×) |
| Knowledge accumulation | absent | not implemented | n/a | memory reuse52/60, persistent process; 74 negative-transfer rejects; Stitch compression1.647× |
| End-to-end economics | workload-dependent | Java/Z3 200–314MB,2–3s native tests | offline SyGuS 0.07–2.2s/env on failure subset, 60 runs46.5s | ~9× fewer discovery actions /~51× curriculum wall; validation overhead29.2 actions warm |
| Peak memory | baseline measured separately | 243.9–313.9MB native tests; 294MB n=8 harness | 44MB wheel; solver low CPU | 25.9MB native; memory artifacts ~1.2MB |

## Largest contributions

- **Unfamiliar mechanism/rule synthesis:** cvc5 (modular arithmetic, bounded verification).
- **Hidden-state:** RALib native finite-register only; no V2 arithmetic hidden; no resolved V2 claim.
- **Strict 80-step:** none improved V2 full; cvc5+Phase17 selector improved V3 18-env subset 6→7/18.
- **Observation/economics:** Stitch-style memory/caching.
- **Knowledge accumulation:** Stitch-style two-memory prototype (only track).
- **Lowest integration complexity:** minimal two-memory layer (Python/Rust); cvc5 optional offline; RALib highest (JVM/data abstraction).

Evidence completeness: RALib V2 bridge/NOT TESTED; cvc5 end-to-end SafeDecisions integration NOT TESTED; Stitch V2/V3 memory integration NOT TESTED. The ranking below is therefore provisional.

## Weighted ranking (evidence-qualified)

Weights: construction30, strict80 25, hallucination15, observation10, knowledge10, economics10. Missing evidence scores 0 with an explicit penalty, not invented values.

| Repository | Construction/30 | Strict80/25 | Hallucination/15 | Observation/10 | Knowledge/10 | Economics/10 | Total/100 | Evidence completeness |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Stitch | 0 (no V2/V3) | 12 (curriculum only, partial) | 4 (validation gate, no fidelity) | 9 | 10 | 9 | **44** | partial |
| cvc5 | 18 (partial failure subset) | 10 (V3 subset improvement only) | 5 (property verification, not fidelity) | 0 | 0 | 5 | **38** | partial |
| RALib | 0 (V2 blocked) | 0 (not tested) | 3 (native CE method) | 0 | 0 | 2 | **5** | low for V2; native hidden-register evidence |

Provisional rank: **1 Stitch-style memory/caching; 2 cvc5; 3 RALib**, with the caveat that Stitch's gains are on a custom repeated curriculum and cvc5's gains are on narrow arithmetic subsets. No repository is API-ready.
