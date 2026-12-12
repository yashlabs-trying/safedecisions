# Restrict grounding to the verified witness

The matching shortcut previously inferred semantics from variable and action names.
It could ignore goal overrides and noncanonical permissions, effects, costs and
initial values. It also repeated dependencies per edge and scanned labels after
matching. `src/assign.rs::shape` now checks the narrow boolean schema, exact
guards and effects, dependency agreement, IDs and entity membership before taking
the shortcut. Other shapes use ordinary compilation and search. Sparse slot names
map to contiguous indices. Only original integer action IDs and slots are kept on
edges. No compiled domain or mutable state is cached.

`src/main.rs::cmd_plan` compiles the selected parameter-free actions in execution
order, replays local IDs with the existing verifier, and reports original IDs.
The ordinary compile command still grounds the complete domain. This optimization
does not speed up arbitrary domains. `tests/assignment_contract.rs` exercises
counterexamples. All 40 paired CLI samples have identical input and plan/ID hashes
and pass independent assignment replay. The historical manifest results agree.

Remaining costs include parsing every edge and releasing the typed IR. Dense inputs
still grow quadratically. A compact graph input might help but would change the
integration contract. No such interface was needed for this experiment.
