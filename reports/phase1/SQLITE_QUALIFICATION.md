# SQLite Qualification

## Scope

Schema pattern (validated by `validate_schema`):
`dept(id INTEGER PRIMARY KEY, name TEXT CHECK(...))`,
`emp(id INTEGER PRIMARY KEY, dept_id INTEGER REFERENCES dept(id), salary INTEGER CHECK(salary>=0))`.
Actions: insert/delete dept, insert/delete emp, update emp dept/salary. Unsupported:
triggers (UNKNOWN), arbitrary SQL, NULL text, non-finite domains.

Encoding: row slots as entity objects; `present` flags; FK as an integer slot
reference; uniqueness/FK as invariants. SQLite itself is the oracle; foreign keys are
enabled and checked.

## Task suite

40 tasks, 8 families × 5 variants, split 24 dev / 16 held-out:

| Family | What it tests |
|---|---|
| insert_dept | single-step insert |
| reassign | FK update |
| delete_order | two-step delete child→parent |
| duplicate_id | unsatisfiable uniqueness (no plan) |
| fk_block | contradictory FK goal (no plan) |
| salary | check constraint/update |
| migrate | two-step move + delete |
| trigger | unsupported trigger → UNKNOWN |

## Results (`reports/phase1/raw/sqlite_results.json`)

| Metric | All 40 | Held-out 16 |
|---|---:|---:|
| Initial projection matches native | **40/40** | 16/16 |
| Plans found | 30 | 12 |
| SAFE plans + successful native replay + goal | **25** | 10 |
| Exhaustively proven no-plan | 10 | 4 |
| UNKNOWN (trigger) | 5 | 2 |
| Greedy one-step baseline success | 20 | 8 |
| False SAFE | **0** | 0 |
| Native executions to validate accepted plans | 35 | 14 |

The 5 trigger plans are found but verify UNKNOWN; 10 no-plan cases are complete
(frontier exhausted) contradictions.

## Fidelity (`fidelity` records)

| Metric | All | Held-out |
|---|---:|---:|
| One-step transitions sampled | 1,800 | 720 |
| Success compared (SAFE/UNSAFE) | 1,575 | 630 |
| Success matches | **1,575/1,575** | **630/630** |
| Predicted next-state projections compared | 224 | 91 |
| Projection matches | **224/224** | **91/91** |
| UNKNOWN (trigger) | 225 | 90 |

A second-state action-learning dataset (4 states: initial, after insert, after delete,
after FK update) adds **280/280** success matches and **65/65** state matches
(`reports/phase1/raw/action_learning.json`).

## Defects found by the fidelity loop

1. **Unary constant-fold bug (core).** `-1` folded to `1` and `!x` to `x`, so negative
   FK guards were rejected. Discovered by the multi-state dataset; fixed in
   `expr.rs`; 3 regression tests added; all suites re-run.
2. **Adapter slot contract.** Inserting into an occupied row slot was rejected by the
   model but native SQL inserted a new row. Clarified the contract in the adapter;
   SQLite still checks all real constraints.
3. **No-op merge precondition** (Git domain, same phase) — see `GIT_QUALIFICATION.md`.

## Decision usefulness

* SafeDecisions found a safe multi-step plan without native trial-and-error, then used
  only **35 native executions** to validate 25 accepted plans.
* One-step greedy fails the 10 two-step tasks; BFS succeeds on all 10 (and correctly
  proves 10 contradictions impossible).
* For this fast local DB the *model transition is slower than a native dry-run*
  (17.6 µs vs 6.2 µs) because uniqueness/FK invariants are O(n²)/O(n). The value is
  planning and verification, not CPU savings. This is an important negative result and
  motivates indexed invariants in Phase 2.

## Unknown behavior

Trigger tasks are UNKNOWN, never SAFE. Disabling `PRAGMA foreign_keys` outside the
importer makes native behavior diverge from the model (demonstrated in
`ADVERSARIAL_VALIDATION.md`); the importer must observe/validate this assumption.
