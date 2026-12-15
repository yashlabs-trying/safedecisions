# 03 — How Construction Works Today

Actual construction is `phase17/discovery.py:discover_environment`:
1. `InteractionAdapter.reset/observe` gives initial observation tuple.
2. `explorer.initialize` snapshots initial state; `available_actions` returns all action labels.
3. `explore(max_actions=0.5*action_budget, max_states=160, strategy=hybrid)`: initial sweep every label once; then choose action with fewest attempts and state maximizing per-action coordinate/pair novelty; execute via snapshot/restore; record accepted/state/reward/terminated/invariants evidence.
4. `synthesize_world_model`: infer coordinate types; detect derived vars by fitting `y=f(other next-state coords)` with shallow expression (size≤50, no nested if); mark remaining coords state; for each action label fit precondition bool expression and effects for changed state vars; fit reward/termination/invariants; compile Python.
5. Iterative loop: `_probe_alternatives` probes observed states where rule alternatives disagree; otherwise random trajectory validation (2 seeds, up to min(45, remaining) steps) predict→execute from observed truth state; mismatches add evidence; re-synthesize; `metadata["validated"]=True` after a clean validation round with used>0; break; re-synthesize once after validation evidence.
6. Optional `compile_graph_ir()` maps flat vars v0..vN with `kind=state/derived`, actions one per grounded label (name=label), effects/pre expressions, reward/termination/invariants; Rust compile/run.

## What is actually discovered?

- **Expression structure over predefined state slots**: assignments, increments/decrements, affine `var ± const`, `var*const`, pairwise sums/sub/products, conjunctions/comparisons/thresholds, if-then-else decision trees, simple derived sums/counts.
- **Parameters/constants**: values fitted to observed numeric constants/actions.
- **Grounded action effects/preconditions**: one rule per concrete action label; no parameter/entity lifting; label strings are opaque; `mod_advance` action labels with parameter suffix treated as separate grounded actions without extracting parameter.
- **Simple derived variables**: functions of other observable state coordinates (e.g., total=sum) if shallow fit and cycle-free.
- **Not discovered**: latent variables/history state; new observation coordinates; entity/object types/axes; relation/constraint schemas; parameterized action schemas; recursive/compositional programs; stochastic transition models; arbitrary unfamiliar algorithms; new rule grammar primitives not in candidate generator (e.g., modulo generation absent despite expression evaluator supporting `%`).
- **Classification**: current system performs **bounded parameter/rule-structure fitting and compositional expression synthesis over observed scalar slots**, not discovery of new state representation or general mechanisms. It can generate executable expressions not literally enumerated (decision-tree combinations), but search space is manually fixed; a mechanism absent from candidate generators cannot be found even with 1800 informative transitions (mod/coupled diagnostics).
