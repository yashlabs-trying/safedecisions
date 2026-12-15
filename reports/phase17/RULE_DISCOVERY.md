# Compact Executable Rule Synthesis

## Representation

- Restricted typed AST (`phase17/expr.py`): constants, variables, unary/binary ops, comparisons, if-then-else.
- Rules: preconditions + conditional effects over state variables; derived-state rules in topological order.
- Compiles directly to existing Graph IR (no new simulation engine, no arbitrary code execution).
- Rule families observed: assignment, increment/decrement, boolean guard/conjunction, conditional effect, sum/dependency propagation, threshold/comparison, arithmetic scaling, derived counts.

## Construction pipeline

```
Observed transitions -> candidate expression generation (bottom-up + inductive bias)
-> constraint filtering (exact consistency on observed feature vectors)
-> decision-tree/boolean-formula fallback
-> counterexample/hypothesis-disagreement probing
-> random trajectory CEGIS validation
-> re-synthesis to eliminate alternatives inconsistent with validation
-> Graph IR compilation (existing Rust Program::compile)
```

## Measured outcome

- Six frozen families learned exact compact rules; derived state discovered automatically (e.g. total_size, row_count, total_qty, ready, healthy, capacity, pending/processed).
- Representative rule counts/sizes are in `evidence/learned_rules_and_graph_ir.json` (compact expressions, no lookup tables).
- 118/120 frozen instances exact; 11/12 unfamiliar semantic probes exact; 0 manual rules.
- Synthesis is deterministic; retained alternatives are bounded and complexity-filtered.

## Limitations

- Deterministic grammar does not express arbitrary software; unsupported/contradictory
  observations return UNKNOWN.
- Grounded actions are compiled per concrete label rather than lifted to fully
  parameterized entity templates; structural transfer across different entity counts is
  not general.
- Scalability boundary in Test H: compact synthesis reached 4 independent variables
  (~98% accuracy) within budget/time; 8 independent variables and 50-deep dependency
  chains terminated at the 15s cap.
