# From facts to stable Graph IR

The constructor observes a named component's current readiness and recursively follows its declared relationships. Each component maps to one bounded integer slot. Each allowed activation maps to an action requiring that slot to be inactive and its direct prerequisites active. Its only modeled effect is enabling that slot. The goal requires the target and its dependencies to be active. All operations cost one. Only the discovered closure needs actions. The detailed control includes unrelated entities. The Rust search engine performs BFS, with a horizon of 12 and a ceiling of 4,096 expansions. Every inactive required component must change once and each operation changes at most one, so a path of that length attains an independent lower bound.

[model.py](../../experimental/phase15/model.py) produces the IR and a separate mapping to concrete parameters. [model15.rs](../../examples/model15.rs) uses Program::compile, IncrementalExecutor, search::plan, verify::check_plan and reference replay. No new transition engine. Compilation and native plan checks establish only modeled consistency. Physical effects and constraints are checked separately. The only IR invariants are bounds. Records, settings and unrelated state are checked by the host. The durable model evidence is the serialized IR plus bindings, not a serialized native executable.

| Evidence class | Source and validity |
|---|---|
| Direct observation | File or DB field, index status and static declaration within this snapshot |
| Derived | Entity resolution, referenced edges, closure, mapped eligibility and integer guards |
| Supplied assumption | Readiness is binary, activation monotone, costs uniform, declared links complete |
| Tentative | Prior that a binary control uses command one to enable |
| Empirical | Three consistent controlled observations, restricted to the measured endpoint |
| Confirmed | Independent execution and postcondition readback on one fixture |
| Unknown | Unsupported structure, absent target, disputed state, behavior beyond the two candidate encodings |

The raw task ID joins provenance, facts, claims, graph, command map, native trajectory, operations, protected-state checks and final outcome. It is not a planner input. In the automatic arm no expected final assignment or order was supplied. The public objective determines the target. The private supervisor can reject an action and the automatic route cannot exploit rejection feedback to search for another order.

**Boundary.** The constructor really infers graph topology and orders operations from files. Human-written adapters still specify what a reference means and what each operation does. This is automatic grounding of a narrow family, not universal semantic discovery.
