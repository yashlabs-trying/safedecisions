# Safety Verification

## Verdicts and scopes

| Verdict | Meaning |
|---|---|
| `SAFE` | The requested property was verified for the **declared scope**, the search/check completed, and the model has no unmodeled elements. |
| `UNSAFE` | A concrete violation exists; a counterexample trace is returned. |
| `UNKNOWN` | The engine cannot certify safety: unmodeled elements, evaluation errors, or budget exhaustion. **Never** returned as `SAFE`. |

Scopes:

1. **`action`** — atomic pre-flight: permitted? invariant after one modeled
   transition? (`verify --horizon 1`)
2. **`lookahead`** — execute the proposed action, then enumerate **every modeled
   continuation** up to the horizon. `UNSAFE` if any reachable transition violates an
   invariant; `SAFE` only if the reachable set was exhausted.
3. **`plan`** — a specific action sequence; `SAFE` means all steps are permitted and
   all invariants hold along it.
4. **`reachability`** — is a forbidden expression reachable within the horizon over
   all modeled actions? `SAFE` means exhaustively unreachable; budget exhaustion is
   `UNKNOWN`.
5. **`compare`** — per-action immediate reward, safety-now, safety-reachable, and a
   bounded best-reward rollout. Bounded values are lower bounds, marked
   `complete=false` when truncated.

## Algorithms

* Single action / plan: deterministic forward simulation with precondition,
  permission, invariant, and bound checks.
* Lookahead / reachability: BFS over states with exact dedup
  (`HashMap<hash, Vec<State>>` + bit-exact equality). Actions with false
  preconditions are not executable and are not expanded. **Any evaluation error on a
  reachable transition aborts to `UNKNOWN`** rather than skipping that action.
* Budget is counted in expanded states. Exhausting it yields `UNKNOWN`, not `SAFE`.
* `check_reachability` ignores invariant violations while searching for the
  forbidden condition (invariants are a separate property); `check_action_lookahead`
  treats any invariant violation on a reachable transition as `UNSAFE`.

## Why this design avoids false SAFE

1. `SAFE` requires `stats.complete == true`, which is only set when the frontier is
   exhausted within the budget.
2. Any unmodeled variable/rule/action forces `UNKNOWN` for exhaustive scopes
   (`is_unmodeled`).
3. Any action-applicability or transition evaluation error on a reachable path
   forces `UNKNOWN`.
4. Invalid actions are never expanded as if they were valid.
5. State dedup is collision-safe (hash + exact value comparison), so a hash collision
   cannot merge distinct reachable states.
6. `available_actions` propagates evaluation errors instead of treating a failing
   action as "not available" (that would silently shrink the successor set).

Observed false-SAFE count in this milestone: **0** across tests and 100 tasks.

### But note

* `SAFE` is relative to the **model**, horizon, and scope. A correct engine over an
  incomplete model can still be wrong about the world.
* For a plan, `SAFE` does not mean "all alternative plans are safe".
* A heuristic planner finding a safe route does not prove universal safety; only
  `check_action_lookahead` / `check_reachability` with complete enumeration does.

## Counterexamples

Every `UNSAFE` verdict carries a `counterexample: Vec<CounterStep>`:

```
{step, action, reward, state_hash, violations[]}
```

The trace is produced from the actual simulated states, not generated prose. Tests
replay a counterexample on the reference executor and confirm the named invariant is
false at the final step (`tests/verification.rs`).

## Verification receipts (designed, not implemented)

For future real-world execution, a receipt should bind:

* model name/version/hash,
* initial state digest,
* action digest,
* verified properties and scope/horizon,
* assumptions and provenance of each referenced variable,
* issuance time and freshness/expiry,
* engine version and options.

It must also record that **state may have changed** since verification. A receipt is
evidence about a modeled state, not an authorization to mutate production. Before
execution, revalidate the state and use compare-and-swap/transactional preconditions
where the target system offers them. Time-of-check/time-of-use races, concurrent
external changes, drift, and partial failures are not solved by this engine.

## Tests

`tests/verification.rs` (9 tests):

* immediate-safe but future-unsafe action (single-step SAFE, 2-step lookahead UNSAFE),
* plan counterexample includes the violating step and invariant,
* reachability finds a forbidden state and proves another unreachable,
* budget exhaustion is UNKNOWN, not SAFE,
* unmodeled action is UNKNOWN,
* counterexample replays to a real violation on the reference executor,
* cycles, unknown references, duplicate writes, aggregate self-reference rejected.

`tests/adversarial.rs` adds overflow, divide-by-zero, invalid object index, grounding
explosion, derived-target writes, and out-of-bounds writes — all fail explicitly and
verify as `UNKNOWN`/compile error, never `SAFE`.
