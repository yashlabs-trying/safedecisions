# One-decision counterfactual experiment

Run `python3 scripts/phase8_compare.py`. See `raw/ablation.jsonl` for all 75 trials.
Five matched seeds per domain, rotated order. Timings are medians in milliseconds.
Every condition uses Rust UCS, a 48-step limit, 15,000 expansions per call, the same
goal and costs, a whole-plan safety check, state fingerprints and independent final
verification. A plans once. B and C additionally enumerate the initial applicable
actions and solve the remaining task per branch. B applies each candidate to an
isolated physical copy. C uses the Rust simulated effects. Both rank total cost
then labels. This tests an additional preview, not whether UCS can dispense with
its own transition model. A has fewer solver calls.

| Domain | A plan / total | B plan / total | C plan / total | Native probes saved per trial |
|---|---:|---:|---:|---:|
| Git | 30.9 / 297.4 | 237.0 / 522.3 | 94.8 / 371.5 | 3 |
| Database | 26.5 / 55.0 | 86.6 / 119.2 | 72.6 / 101.8 | 2 |
| HTTP | 25.0 / 926.7 | 74.5 / 868.1 | 76.0 / 840.0 | 2 |
| Configuration | 22.7 / 86.9 | 49.3 / 112.8 | 43.9 / 105.3 | 1 |
| Cross | 38.1 / 1222.9 | 338.8 / 1624.7 | 178.4 / 1425.8 | 5 |

All 25 triplets had equal cost and passed. All 65 B/C branch outcomes matched.
C saved 65 exploratory writes or other real operations over B. Git and cross show
the clearest latency advantage over copies. Conventional planning was fastest at
planning in every family. No improvement in decisions, unsafe operations avoided
or unique need for extra simulation was demonstrated. The file case had only one
applicable initial action. HTTP probes concerned port selection before startup.
The experiment excludes cloning running processes, restart drift and arbitrary
external state. Initial setup and cleanup are outside wall time. CPU includes
child usage through cleanup, Linux process I/O reflects cache effects, and the child
RSS field is a cumulative high-water mark, not a per-condition tree measurement.
Small samples and host variation limit inference.
