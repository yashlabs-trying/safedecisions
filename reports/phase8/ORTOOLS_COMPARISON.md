# OR-Tools 9.15.6755

Use the command in FAST_DOWNWARD_COMPARISON.md. `raw/industry.jsonl` contains
five repetitions of the same 42 assignment inputs. Both routes found all 33
feasible assignments and left nine infeasible on every repetition. The specialized
linear assignment or unit-flow adapter enforces compatibility and emits a topological
order. Source-state replay verifies both outputs.

The median time per 42-task batch was 43.41 ms with in-process Python OR-Tools
versus 1,273.52 ms with the Rust CLI. Individual medians were 0.882 and 29.761 ms.
Rust's reported matching time was 0.765 ms versus 0.493 ms for the adapter call.
These are different boundaries. The adapter is warm after import. Rust includes
a new process, JSON generation, loading and grounding on each task. This is an
integration result, not a cold-to-cold or kernel speed claim. No demonstrated
native win over OR-Tools.

CP-SAT additionally attained independently calculated makespan lower bounds
7, 7, 9, 9 and 11 on five two-worker unit-duration barrier schedules. The native
engine has no equivalent scheduling backend. See OPTIMIZATION_COVERAGE.md for
independent exhaustive linear assignment, flow and multidimensional checks.
No external solver is bundled with the Rust binary.
