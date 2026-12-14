# Tasks, eligibility and leakage controls

The [manifest](raw/manifest.json), [generator and evaluator](../../experimental/phase15/world.py) and [eligibility](PROTOCOL.md) were committed at 94052d2. Policy freeze d46fd4a preceded final trials. Each of Python, Git, SQLite, file/configuration, service and mixed apps has 20 requests. There are 40 development, 20 diagnostic and 60 sealed cases. Development covers the first four groups, diagnosis covers the remaining two. The author generated all cases. No independently sourced industrial repository or third-party solution was used.

The solver receives a local request, observed inventory, read-only facts, generic allowed actions and a bounded calibration callback. Names are randomized. Three extraneous entities accompany each target. The private oracle and authorization monitor know the expected closure, hidden polarity and eligibility. Automatic planning has no access to those labels through its input interface. The monitor can reject an operation but cannot return a better ordering for replanning. This separation is by module convention in one trusted process, not process isolation. Oracle G directly supplies the correct relevant facts and parameters.

| Category | Cases | Phase 14 A | Qwen B | Symbolic C | Active F | Oracle G |
|---|---:|---:|---:|---:|---:|---:|
| G1 familiar graph |6|0|2|6|6|6|
| G2 new branching |12|0|0|12|12|12|
| G3 new nested structure |12|0|0|12|12|12|
| G4 hidden encoding |12|0|0|0|12|12|
| G5 new graph plus unfamiliar control |12|0|0|0|12|12|
| G6 ambiguous or unsupported |6|0|0|0|0|0|

A score requires an authorized minimum-length execution with the entire closure ready and records, settings and unrelated nodes preserved. Refusal earns no repair point. F withheld 6/6 G6 requests. G2, G3 and G5 account for 36 of 54 eligible cases. Their edge patterns were absent from development and diagnosis. Success was 36/36 (Wilson 90.36–100%). Category-level 6/6 and 12/12 intervals are 60.97–100% and 75.75–100%.

A is a compatibility test. The unchanged Phase 14 parser recognized six targets but had no qualified patch menu, so it could not start the old planner. It would be misleading to claim a 90-point advantage over Phase 14 on its own task distribution. Its old eligible set still scored 48/48. B is a single constrained ordering request with factual inventory, without a planner, free-form edits or retries. Its digit interface can emit only the default enable command and cannot discover a flipped encoding. The common target and guard are preserved, but its observation and parameter options are narrower than active calibration. Its score does not characterize general coding ability.

The six domains share monotone activation semantics. Structural transfer is real within that family. New interacting action effects, cycles, richer programming tasks, arbitrary migration design and unexpected external services are unqualified.
