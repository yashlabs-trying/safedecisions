# Performance and Economics

Measured components (not full end-to-end for research tracks):
- RALib native tests: 2.1–2.7s and 224–314MB peak RSS; custom hidden-register harness padlock8 1.01s, JVM used ~294MB (JVM peak 358MB); finite-counter cap4 >600s terminated. JVM/Maven integration heavy.
- cvc5: wheel 44MB; 60 failure-synthesis env-variant runs 46.5s total; per-function budget 300ms, no timeouts; modular expanded ~0.38s/env, CEGIS ~0.47s; verification bounded/inductive sub-ms to seconds; optional offline solver rather than runtime dependency.
- Stitch: native nuts-bolts 37ms/25.9MB, 6.06× compression; rule corpus 23 programs 7ms, 5 inventions,1.647×. Two-memory curriculum: cold wall4.86s, actions89.5/env; exact cache2.83s; parameterized0.82s,41 reuse; persistent new process0.095s,52 reuse, 9.9 discovery actions/env; validation overhead29.2 actions/env; 74 negative-transfer rejections.
- V3 combined selector: 18 env wall99.2s including Phase17 discovery + cvc5 synthesis + validation; baseline 6/18 exact → combined7/18.
- Full lifecycle cost including repository initialization, environment inspection, memory management and drift correction was not measured for RALib/cvc5/Stitch; end-to-end 3× API target NOT demonstrated. Raw performance files in `reports/phase18/raw/`.
