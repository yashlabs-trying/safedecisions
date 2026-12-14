# Query Efficiency and Minimum Data Requirements — Test B

## Method

Four finite deterministic environments (hidden internal state `b_hidden`, filesystem `b_fs_cap3`, database `b_db_basic`, software pipeline `b_swe_basic`), budgets `[0, 1, 5, 10, 20, 50, 100, 500, 1000]` **real environment actions** (all underlying steps, not high-level queries), reproducible seeds, held-out evaluation 80 episodes × 25 steps = 2,000 predictions per learned model. Compared: random exploration + passive RPNI; breadth-first exhaustive exploration + passive RPNI; active L*, KV and L# with `StatePrefixEqOracle` under the same real-action cap (if a budget is exhausted mid-learning the last emitted hypothesis is returned and marked aborted). One seed per point; small-sample confidence is limited and reported as descriptive.

RPNI data were converted to AALpy's Mealy format `(prefix_inputs, last_output)`, prefix-closed. Active-learning budgets cap **all** SUL actions including equivalence-oracle steps.

Reproduce: `PYTHONPATH=. python experiments/exp_b.py`.

## Minimum budgets to reach thresholds (real actions)

| Env | Method | ≥90% | ≥95% | ≥99% | 100% (held-out) |
|---|---|---:|---:|---:|---:|
| hidden (3 actions, 4 states) | L* | 20 | 1000 | 1000 | 1000 |
| | KV | 5 | 1000 | 1000 | 1000 |
| | L# | 5 | 100 | 100 | 100 |
| | random + RPNI | 10 | 50 | 50 | 50 |
| | exhaustive + RPNI | 5 | 500 | 500 | 500 |
| fs_cap3 (5 actions, 7 states) | L* | 1000 | 1000 | 1000 | 1000 |
| | KV | 500 | 500 | 500 | 500 |
| | L# | 100 | 500 | 500 | 500 |
| | random + RPNI | 500 | 1000 | never ≤1000 | never ≤1000 |
| | exhaustive + RPNI | never ≤1000 | never | never | never |
| db_basic (7 actions, 6 states) | L* | 1000 | 1000 | 1000 | 1000 |
| | KV | 500 | 500 | 500 | 500 |
| | L# | 500 | 500 | 500 | 500 |
| | random + RPNI | never ≤1000 | never | never | never |
| | exhaustive + RPNI | never ≤1000 | never | never | never |
| swe_basic (5 actions, 8–9 states) | L* | 1000 | 1000 | 1000 | 1000 |
| | KV | 500 | 500 | 500 | 500 |
| | L# | 500 | 500 | 500 | 500 |
| | random + RPNI | 1000 | never ≤1000 | never | never |
| | exhaustive + RPNI | never ≤1000 | never | never | never |

Selected accuracy trajectories (held-out): `b_fs_cap3` at budget 500: L* 1.000, KV 1.000, L# 1.000, random+RPNI 0.918, exhaustive+RPNI 0.763. `b_db_basic` at 500: KV/L# 1.000, L* 1.000 (budget not reached? L* had aborted earlier in table? table shows ≥100 and 500 thresholds per output; best 1.0), random+RPNI 0.868, exhaustive 0.639. `b_swe_basic` at 500: KV/L# 1.000, random+RPNI 0.748, exhaustive 0.781.

## Efficiency findings

- **Active learners are far more action-efficient than passive RPNI from random traces** on non-trivial multi-action systems: KV and L# reached 95–100% at 500 real actions where random traces needed 1,000+ or never reached the threshold within 1,000; passive RPNI overfit traces into 144–267-state models on these tiny worlds.
- **L* was less sample-efficient than KV and L#** in these runs: 1,000 actions needed for exact models vs 500 for KV/L# on fs/db/swe; L# reached 100% on hidden at 100 actions vs 1,000 for L*.
- **Exhaustive BFS traces are poor for passive learning under tight budgets**: spending the budget on all words of depth d leaves too few observations for deeper behavior; accuracy stays 0.64–0.88 at 1,000 actions.
- **Reset/caching/query accounting**: logged learning queries are words, not steps; e.g. Test A showed 65,535 membership queries but 397,526 real actions and 66,305 resets. `CacheSUL` saved repeated queries (Test A cache_saved 5–128 per run), but every equivalence-oracle `step` still executes on the real environment (oracle steps were included in budgets).
- **Dangerous early stop**: at budget 500 on `b_hidden`, L* returned a 1-state model with 90.55% held-out accuracy after only 42 real actions (no counterexample found by the weak StatePrefix oracle) instead of using its budget; at 1,000 actions it found the 4-state model. This is false acceptance, not sample efficiency.
- **Observation reduction vs random**: L#/KV vs random was about **2×** on filesystem/database/software thresholds (500 vs 1,000 or random failing), worse on hidden state (random hit 95% at 50 actions by chance, active needed 100–1,000), and L* needed 1,000 where random needed 1,000 or failed. The **3× observation-reduction qualification target is not demonstrated** (PARTIAL/FAIL).

## Qualification status

- Minimum budgets depend strongly on environment and oracle; active learning has a clear efficiency advantage on plug-in systems with many actions (KV/L# best overall; L* least efficient; RPNI from random traces worst).
- 3× reduction vs random: **FAIL**; about 2× on three representative environments, negative on one, with single-seed uncertainty.
- Exact observable equivalence: only established on held-out predictions and (for small worlds) conformance tests; not universally proved.
