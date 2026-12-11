# World-Model Design

## Contract (as implemented)

```
observe(environment)        -> compact projection (tables/rows, branches/files)
compile(observation)        -> Graph IR JSON + assumptions
predict(model, action)      -> predicted success + projected next state
execute_isolated(env, act)  -> native result in a throwaway/copy environment
compare(prediction, real)   -> structured discrepancy
```

Only concrete functions exist. There is no adapter trait hierarchy, no plugin system,
and no runtime dependency from the Rust engine. Importers/validators are optional
Python scripts (`scripts/sqlite_world.py`, `scripts/git_world.py`).

## Separation of preparation and execution

* **Preparation** (allowed to be expensive): schema/projection import, Graph IR
  generation, native oracle setup, compilation.
* **Execution** (hot path): unchanged Rust executor. No Python, SQLite, Git, network,
  or LLM call is made during a transition. Verified with `ldd` and a cleared-environment
  run (`scripts/offline_check.sh`): the binary links only libc/libm/libgcc and runs
  `compile/simulate/verify` with `env -i`.

## Relational encoding without a new IR

The selected domains need relations (table→row, branch→file, FK, merge). This was
encoded with the **existing one-axis IR**:

* Each table gets an entity type with a fixed number of row slots
  (`Dept`/`Emp`, `BF` = branch×file).
* `present(entity)` denotes row existence; `id`, `dept`, `salary`, `head`, `wt` are
  per-entity variables.
* A FK is an integer slot reference (`e_dept(e)`), with an invariant:
  `present(e) => dept == -1 || exists(d, present(d) && d == dept)`.
* Uniqueness is a pairwise `forall` invariant over present rows.
* A branch×file relation is an enumerated product entity (`BF` objects).

This avoids a graph database, multi-axis language changes, and new runtime
representations. Cost: uniqueness/FK invariants can be O(n²) or O(n) per transition
(measured; see `SQLITE_QUALIFICATION.md`). For these small decision models that is
acceptable; at larger n an indexed invariant/aggregate would be required.

## Assumptions and provenance

* SQLite: `PRAGMA foreign_keys=ON`, the documented schema subset, no triggers (except
  the deliberately unsupported trigger task), no NULL text, finite value domains.
  `validate_schema` checks columns, the foreign key, FK enforcement, and triggers.
* Git: two branch worktrees, three files, no concurrent users, no rebase/cherry-pick,
  no arbitrary code merges. The adapter enforces the protected-file policy.
* Slot allocation is an adapter resource contract: inserting into an occupied slot is
  outside the action's declared semantics; SQLite still enforces all id/FK/CHECK
  constraints independently.

Unsupported behavior (triggers, arbitrary SQL, unknown Git state) is marked
`unmodeled` and verifies as `UNKNOWN`.

## Discrepancy record

Every fidelity comparison produces:

```
task, action, predicted (SAFE/UNSAFE/UNKNOWN), native_ok,
match_success, match_state, native_error
```

These records are the raw input for Phase 2 refinement; Phase 1 does not automatically
promote corrections into safety rules.

## Evidence metadata

The IR already supports `provenance` and `unmodeled` per variable/rule/action.
Importers set a description and `unmodeled` where required. No provenance object is
consulted on the transition path; it is compile-time metadata only.
