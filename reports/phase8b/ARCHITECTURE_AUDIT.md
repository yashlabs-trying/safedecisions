# Architecture audit

The reference is df1457fa32b183ca2d23a1cba3fe92b927b4f13d. A separate local
clone under target/phase8a-reference remained outside tracked edits. Baseline
`raw/before.json` covers 117 code files including harnesses, 13 Rust modules,
139 public declarations by lexical count and 7,002 physical lines under src.
Source changes were confined to existing responsibilities. The Python benchmark
and examples are separate from the Rust runtime.

| Responsibility | Entry and boundary |
|---|---|
| IR | src/ir.rs:16–182 deserializes the finite schema. Unknown fields now fail. |
| Expressions | src/expr.rs:105–249 tokenizes, 250 onward parses, 848 onward evaluates operators. |
| Compilation | src/compile.rs:220–638 validates symbols, variables, rules and actions. Parameter expansion starts at 1435. |
| State | src/state.rs:31–119 maintains chunked COW state. Equality checks concrete values after hash matching. |
| Dispatch | src/main.rs:203–265 chooses exact assignment only after src/assign.rs:32–132 recognizes all constraints. |
| Planning | src/search.rs:165–729 implements search. Specialized graph matching is in src/assign.rs:134–258. |
| Simulation | src/exec.rs:35–65 shares permission and applicability semantics. Full and incremental rule evaluators remain independent. |
| Verification | src/verify.rs:109–521 checks concrete plans, action lookahead and forbidden-state reachability. |
| Real execution | scripts/phase8_run.py:204–268 calls fixture actions, compares observations and checks independent evidence. Recovery trials are separate. |

Previous Git copy, FK-column and assignment replay findings were checked against
the implementation. Historical phase counts are regression evidence only.
The benchmark modules src/bench.rs and src/taskgen.rs remain CLI-reachable.
Removing them would break existing commands. No HTTP server runs as part of
ordinary Rust planning. The reference interpreter remains useful for differential
tests. No new Rust dependency, unsafe block, model integration or hosted component.

The source inventory is exhaustive for repository Rust, Python and shell files in
the four code roots. The security review concentrated on native dispatch, transition
and verification paths and the current disposable runner. Earlier experimental
model-provider scripts are outside the execution trust boundary. They have not all
received a line-by-line security audit.
