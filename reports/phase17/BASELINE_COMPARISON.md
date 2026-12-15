# Baseline Comparison — Phase 15 vs Phase 17

| Dimension | Phase 15 / REALITY-QUAL baseline | Phase 17 measured |
|---|---:|---:|
| Core computational correctness | 192,000/192,000 differential; 3,638/3,638 snapshot/branch; 975/975 real ops; 68 core tests | Core unchanged; 68/68 tests pass; 180,000/180,000 learned-model transitions; 120/120 native compile/run |
| Unfamiliar semantics discovery | 0/12 | 11/12 (91.7%) |
| Frozen unfamiliar suite automatic construction | 0/120 admissible without adapters | 118/120 (98.3%) exact valid schedules; native 120/120 |
| Familiar activation construction | 24/24 with manual/probed adapters | 12/12 unfamiliar activation probes 11 exact (one 98.7%); 24/24 analogous fixtures |
| Incorrect accepted predictions with omitted mechanism | 99.85% stress case; median first error 3 | 0 silent on validated models; partial-model corrupted scenario first error still 3, but boundary refuses/repairs; validated 18/18 10k-step exact |
| False SAFE on partial models | 3,000/3,000 | 0/3,000 (UNKNOWN boundary) |
| Hidden actuator polarity after observable change | 0/20 | 20/20 (latency 1) |
| Invalid adapter detection | weak (24/24 only with oracle/one-probe; default 19/24) | 30/30 hybrid (100%), 0 false rejections; 29/30 info-gain; 28/30 random/conformance |
| RL experience admission | absent | class 1/2/3, quarantine, duplicate detection, 78/78 contamination rejected, 3/3 original + 3/3 novel reward hacks rejected |
| Reward hacking prevention | 0/3 | 3/3 original, 3/3 novel |
| Construction cost | phase15 task-specific (24 activation fixtures, ≤48 probes at high budget) | median 400 actions / 900 interactions / 3.7s per frozen world (Python synthesis; SQLite ~19s) |
| Scalability | task-specific constructor | compact rule synthesis ~4 independent vars; explicit enumeration fails ≥4 vars under caps |
| Integrity | 6 stale hash mismatches unresolved | documented reconciliation, original manifest preserved |

## Honest summary

Phase 17 addresses the environmental-intelligence gap (automatic construction, rule
discovery, falsification, competing hypotheses, uncertainty boundary, correction and
RL admission) without modifying the strong simulation core. It does not demonstrate
general intelligence, arbitrary software modeling, scalable synthesis beyond small
compact-rule worlds, or economic superiority for one-off tasks. Remaining failures are
documented in `FAILURE_ATLAS.md`.
