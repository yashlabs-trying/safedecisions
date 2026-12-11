# Graph IR Specification (version 1)

The Graph IR is a versioned JSON document (`"version": 1`, defaulted). It is a
**data format**, not a general programming language. Unknown JSON fields are
ignored by `serde`; unsupported *semantics* are rejected by the compiler, never
silently coerced.

Top-level (see `src/ir.rs`):

| Field | Type | Required | Meaning |
|---|---|---|---|
| `name` | string | yes | Domain identifier |
| `version` | int | no (1) | IR schema version |
| `description` | string | no | Provenance/notes |
| `types` | `{string: [string]}` | no | Entity types → finite objects |
| `enums` | `{string: [string]}` | no | Enumeration types (lowered to bounded ints) |
| `constants` | `{string: bool|int|real}` | no | Global constants |
| `variables` | `VarSpec[]` | yes | State and derived variables |
| `actions` | `ActionSpec[]` | no | Grounded action schemas |
| `rules` | `RuleSpec[]` | no | Derived/update rules |
| `invariants` | `string[]` | no | Must hold in every reached state |
| `terminations` | `string[]` | no | Boolean terminal predicates |
| `goal` | string | no | Default planning goal |
| `heuristic` | string | no | Optional numeric A*/beam heuristic |
| `reward` | string | no | Numeric reward expression |
| `horizon` | int | no | Episode horizon |
| `discount` | real | no (1.0) | Discount factor (recorded; planners use reward sums by default) |
| `max_ground_actions` | int | no (4096) | Grounding safety cap |

## Variables (`VarSpec`)

```json
{"name":"load","kind":"state","type":"real","entity":"Service",
 "default":1.0,"min":0.0,"max":10.0,"init":"real(?x)+2.0",
 "provenance":"modeled-estimate","unmodeled":false}
```

* `kind`: `"state"` (mutable, writable by effects and read by rules) or
  `"derived"` (must have exactly one rule; **cannot** be written by actions).
  Unknown kinds are rejected.
* `type`: `bool`, `int`, `real`, or an enum name / `enum:Name`.
* `entity`: optional **single** entity axis. `n` contiguous slots are allocated,
  one per object, in declaration order. Multi-axis (relational) variables are not
  supported and cannot be expressed.
* `default`: type-checked; enum defaults may use the object name.
* `init`: optional expression evaluated once at reset. For entity variables, `?x`
  ranges over the entity type, enabling per-object initialization
  (`"?x < 3"`, `"real(?x)+2.0"`).
* `min`/`max`: optional bounds enforced on every write (effects, rules, init).
  Enum types get `[0, n-1]` automatically.
* `provenance`: free-form tag recorded in `compile --json`.
* `unmodeled`: marks the variable as not faithfully modeled; any model containing
  one can never produce `SAFE`.

## Constants and enums

Constants are values only, never expressions. Enums are stored as integer indices
with automatic bounds. Object names are resolved per entity type at compile time;
an object from the wrong type is a compile error.

## Expressions

Grammar is implemented in `src/expr.rs`. Summary:

```
expr := implies
implies := or ('=>' implies)?
or := and ('||' and)*
and := not ('&&' not)*
not := '!' not | compare
compare := add (('=='|'!='|'<='|'>='|'<'|'>') add)?
add := mul (('+'|'-') mul)*
mul := unary (('*'|'/'|'%') unary)*
unary := '-' unary | '!' unary | primary
primary := number | 'true' | 'false'
         | 'if' expr 'then' expr 'else' expr
         | agg '(' '?'id 'in' type ',' expr ')'
         | id '(' args ')' | '?'id | id | '(' expr ')'
agg := 'sum'|'min'|'max'|'count'|'forall'|'exists'
```

* Variables: `x` (global) or `x(?s)` / `x(obj)` / `x(0)` (entity-indexed).
  Dynamic indices (e.g. `x(y(?s))`) are **unsupported** and rejected.
* Aggregations bind `?var in Type`; nesting is supported.
* Functions: `abs, sqrt, floor, ceil, round, pow, min, max, clamp, int, real`.
* Entity/enum references evaluate to their integer index; `?x` alone is an integer.
* Types: numeric arithmetic with int/real promotion; `/` is real division; `%`
  requires ints; `&&/||/!/=>` require bool; comparisons on numeric or same-type bool.
* `if` requires a bool condition and compatible branch types.
* Integer operations are **checked**; overflow is an error. Division/modulo by zero
  is an error. NaN state values are rejected.
* The parser enforces a nesting depth of 512 and a token limit of 200,000.

## Rules (`RuleSpec`)

```json
{"target":"utilization","expr":"if cap > 0 then load / cap else 0.0"}
{"target":"headroom","foreach":"Service","expr":"slots(?x) - load(?x)"}
```

* `target` must be a `derived` variable.
* `foreach` must match the target's entity type; the rule runs once per object with
  `?x` bound. Without `foreach`, the target must be global.
* A target may not be referenced as a whole variable inside its own rule (e.g.
  `target := sum(target(?y))`); this is rejected as ambiguous.
  Self-reference through the presence variable (`v := v + 1`) is allowed and reads
  the pre-step value.
* Rules are topologically sorted by their variable dependencies. Multi-rule cycles
  are rejected; only self-reference is permitted.

## Actions (`ActionSpec`)

```json
{"name":"scale",
 "params":[{"name":"s","type":"Service"},
           {"name":"n","type":"int","min":0,"max":8}],
 "pre":["?n <= 8"],
 "requires":["can_modify(?s)"],
 "effects":[{"target":"replicas","index":"?s","value":"?n"}],
 "cost":1.0,"unmodeled":false}
```

* Parameters are grounded over finite domains: entity objects, enum values,
  `bool` (`false,true`), `int` (`values` or `min..=max`), `real` (`values` only).
* Grounding order is deterministic; total count is capped by
  `max_ground_actions` and exceeding it is an error (no silent truncation).
* `pre` are preconditions; `requires` are permission requirements. Both are
  evaluated on the pre-state and must be bool. Failure yields an `ActionRejected`
  error, and verification reports `UNSAFE` (not permitted).
* `effects` are **simultaneous assignments** to `state` variables. Indexed targets
  require an index resolving to one object; duplicate writes in one action are a
  compile error. Effects cannot target derived variables.
* `unmodeled` marks an action whose real effect is not faithfully modeled.

## Invariants, goal, reward, termination

All are expressions. Invariants and terminations must be bool. Reward and heuristic
must be numeric. Invariants are evaluated after every transition (and at reset);
violations are reported but do not silently halt simulation — the caller/verifier
decides. `terminations` mark terminal states; horizon truncation is handled by the
caller/planner.

## Provenance and uncertainty

Every variable and rule may carry `provenance` and `unmodeled`. `compile --json`
exposes both. The engine currently uses a **conservative** rule: any unmodeled
variable/rule/action makes `available` verification results `UNKNOWN` for
exhaustive scopes. Finer-grained provenance-aware scoping is future work.

## Explicitly unsupported (rejected, not approximated)

* Multi-axis relational fluents and pairwise relationships.
* Dynamic variable indexing.
* Stochastic/continuous transitions and random variables.
* Action effect ordering / partial failure / compensating transactions.
* Temporal logic beyond bounded reachability.
* KL/entropy/... RDDL functions.
