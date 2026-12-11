# Transition Semantics

This document is normative for the implemented engine. Where the upstream RDDL
semantics differ, the difference is called out explicitly.

## Definitions

* **Slot** — one scalar storage cell. Global variable: 1 slot. Entity variable with
  `n` objects: `n` contiguous slots in object order.
* **State** — a vector of `slots` typed values (`bool | int | real`; enums are
  bounded ints).
* **Rule** — a `derived` assignment, evaluated in topological order.
* **Effect** — a simultaneous assignment to a `state` variable by an action.

## Compilation-time guarantees

1. Types are checked; every expression is assigned a static type.
2. Every variable reference resolves; entity/enum object names resolve.
3. Every `derived` variable has exactly one rule; actions cannot write them.
4. Rule dependency graph is acyclic (self-reference excepted) and is topologically
   ordered. Levels and dependency edges are reported by `compile`.
5. Action grounding is finite and capped; duplicate effect writes are rejected.
6. Bounds (`min`,`max`) and enum ranges are known.
7. Any model containing `unmodeled` elements is flagged.

## Initial state

1. Allocate defaults for every slot.
2. Evaluate per-variable `init` expressions **in declaration order** against the
   partially initialized state. For entity variables, each slot is initialized with
   its `?x` binding.
3. Coerce and enforce bounds.
4. Evaluate **all rules once in topological order** (full recomputation) so derived
   values are consistent. This is exactly what a full-recompute step does.

## `transition(state, action) -> (next_state, reward, diagnostics)`

### Step 1 — Validate

Evaluate the action's `requires` (permissions) then `pre` (preconditions) against
the **pre-state**. Any false predicate ⇒ `ActionRejected`; the state is unchanged.
Evaluation errors (overflow, div-by-zero, missing value) are errors, not `false`.

### Step 2 — Evaluate effects (simultaneous)

For every effect, evaluate its right-hand side **against the pre-state** with the
action parameters bound. Then apply all writes. Effects never observe each other's
writes. Duplicate slots are impossible (compiler-enforced).

> **Explicit choice:** effects are applied **before** rules. This differs from RDDL,
> where CPFs compute `s'` from the old state and action. In SafeDecisions, `state`
> variables are direct action-written configuration; `derived` variables are
> recomputed. This makes the semantics simpler and deterministic. It is documented
> here and enforced by the compiler (actions cannot write derived targets).

### Step 3 — Recompute rules

Rules are evaluated in the compiler's topological order against the
effect-updated state. When a rule is evaluated, references to **earlier** derived
rules see their new values; a reference to its **own** target sees the pre-step
value (the slot has not been overwritten yet). Rules may not aggregate over their
own target.

* Full recomputation (reference): every rule, every object.
* Incremental execution: see `INCREMENTAL_EXECUTION.md`; the resulting state is
  required to be identical (differentially tested).

Coercion (`Int↔Real` where lossless) and bounds are enforced on every write.

### Step 4 — Reward, termination, invariants

* `reward` is evaluated on the final next-state. Missing reward ⇒ `0.0`.
* `terminated` is true if any `terminations` predicate is true on the next-state.
* Every invariant is evaluated on the next-state and returned as
  `(name, holds)`. `check_state_invariants` in upstream raises/returns false;
  SafeDecisions returns diagnostics and lets verification decide.
* Horizon truncation is **not** part of `transition`; planners and the CLI stop at
  `horizon`. (`RDDLEnv` truncates at horizon internally; our executor does not.)

### Step 5 — Immutability

`ReferenceExecutor::step(&[Value])` never mutates its input; it returns a new
vector. `IncrementalExecutor::step(&State)` forks first and returns a new `State`.
The parent `State` is never mutated. `Branch`/`snapshot` semantics are covered in
`STATE_BRANCHING.md`.

## Determinism

* No randomness in the current milestone. Given the same compiled program and state,
  transitions are deterministic.
* Iteration over `BTreeMap` (entities, constants, bindings) and deterministic
  grounding order keep compiles and state serialization reproducible.
* Floating-point operations use IEEE `f64`; state identity compares bit patterns
  (`-0.0` normalized to `0.0`; NaN rejected).
* Integer arithmetic is checked; overflow aborts the step with an error rather than
  wrapping or saturating.

## Errors versus unsafe

| Situation | Result |
|---|---|
| Precondition/permission false | `ActionRejected` at runtime; verification `UNSAFE` (not permitted) |
| Arithmetic overflow / div-by-zero / bound violation | Runtime error; verification `UNKNOWN` |
| Invariant false after transition | Step succeeds and reports it; verification `UNSAFE` with counterexample |
| Unmodeled variable/rule/action | Verification `UNKNOWN` |
| Search budget exhausted | `UNKNOWN` (never `SAFE`) |
| Action/plan valid and all invariants hold in scope | `SAFE` |

## What is *not* claimed

* These semantics are for a **deterministic, finite, typed** model. Stochastic
  transitions, continuous dynamics, and external events are not implemented.
* A valid transition is not evidence that the model matches reality. Model fidelity
  is a separate concern (`MODEL_FIDELITY.md`).
