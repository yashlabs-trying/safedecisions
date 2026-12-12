# Independent verifier audit

Reproduce the five paired probes with scripts/phase8b_audit.py. The exact JSON
responses and process exits are in raw/before.json and raw/after.json.

| Probe | Frozen Phase 8A | Audited |
|---|---|---|
| Disallowed action after termination | SAFE | UNSAFE |
| Forbidden state reached on terminal edge | SAFE | UNSAFE |
| Initial invariant false, first operation repairs it | SAFE | UNSAFE |
| Negative action cost | Compiled | Rejected |
| Misspelled permission key | Compiled | Rejected |

src/verify.rs:115–213 now checks initial invariants and rejects remaining actions
after termination. At 378–514, reachability checks the successor before discarding
terminal nodes. Lookahead does not expand the terminal successor. Plan safety and
objective attainment remain separate properties. A SAFE verdict does not authorize
a real operation or imply that an arbitrary goal was reached.

scripts/phase8_run.py:95–160 validates original records, composite references,
unique index scope, repository ancestry, unchanged consumer code, config and live
HTTP identities. Seven corrupted final states were rejected in raw/negative_controls.json.
Two added database mutations preserve row contents but remove constraints. The
previous index-column check alone accepted a non-unique replacement. The prior
foreign-key integrity query could not prove a missing FK was declared.

Reproduce using the controls section of scripts/phase8b_retest.py. This is a finite
mutation suite. Arbitrary application semantics and every possible schema defect
remain outside it.
