# Long-Horizon Comparison

- Phase17-Q authoritative V2: 18/18 validated exact models completed 10,000 steps; on 56 discovered-successful V2 models strict open-loop 80-step 52/56 (92.9%), 1,000 38/48, 10,000 36/48; across all120 strict80 57/120.
- V3 baseline in this phase: only 80-step evaluated; 14/36 exact. No 1,000/10,000 V3 results were produced by any research track; RALib/cvc5/Stitch were not integrated into open-loop V3 simulation. These are **NOT TESTED**, not successes.
- Stitch curriculum long-horizon: memory-enabled and cold configurations used the same exact underlying rules; completion 56/60 vs54/60 but this is a curriculum result with validation-selected rules, not a general 80-step V3 improvement. Changed-mechanism 6/6 still fail; no attribution of fidelity to Stitch.
- cvc5 verification: bounded/inductive properties prove/refute **encoded models**, not reality; correct resource model bounded horizon>10 timed out; corrupted rule counterexample found up to1000. It cannot be reported as long-horizon fidelity.
- RALib: native hidden-register learned automata finite; no V2 80-step bridge -> no long-horizon claim.
- Therefore the maximum demonstrated reliable horizon remains Phase17-Q's exact learned-model controls (10,000 in controlled cases) and not a new research-repository improvement.
