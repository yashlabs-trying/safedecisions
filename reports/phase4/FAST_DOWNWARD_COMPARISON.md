# Fast Downward Comparison

## Status: UNTESTED

Fast Downward was cloned and **built successfully** (`00e3620`, LICENSE.md,
`builds/release/bin/downward`, ~179 MB). CLI help executes.

No PDDL encoding of the 30 tasks was implemented, so no planning comparison was run.
This is a coverage limitation of our work, not a Fast Downward failure.

## What would be required

* Encode SQLite row/FK/uniqueness and Git branch/file operations in PDDL.
* Grounded numeric/resource constraints would need finite encodings.
* Translate goals/invariants and action costs.
* Run a satisficing configuration (e.g., `lama-first`) and an optimal configuration.
* Validate semantic equivalence against independent native verifiers.
* One CPU thread, 60 s timeout, 2 GB limit.

## Expected strengths (not measured here)

Fast Downward's heuristic search and optimal planning are likely stronger than our BFS
on difficult structured state spaces. Its bottleneck is encoding/model construction and
the mismatch with executable SQLite/Git semantics.

## Decision

**UNTESTED.** Do not claim a comparison or a 2× planning advantage. The next smallest
Phase 5 experiment is a PDDL encoder for one task family plus a single Fast Downward
run on identical tasks.
