# Hybrid Mechanism Composition
## Implemented hybrid representations (`phase25/hypotheses25.py`)
- `guarded_flag_counter`: bool flag + int counter; toggle flips flag, increment applies only while flag true, claim resets counter; caps 2/3/4, initial flag/counter variants.
- `guarded_two_flags`: owner/admin-like guarded boolean transitions (toggle, conditional promotion, write guard).
- `counter_pair_independent`: two counters with separate increment actions + shared claim/reset.
- `counter_pair_coupled`: producer increments counter a, consumer transfers/decrements a and increments b, flush resets both (caps/thresholds).
- Extended parameter/initial ranges: capped counter caps 5/6/8 and counter initial 3.
- Residual last-two-action predictive-state hypothesis only when residual analysis flags structure.
These are generic action-label/parameter instantiations; no benchmark ids/truth. Spatial IR bridge supplies observed affine difference mechanisms; hybrid families supply discrete hidden variables/guards that Spatial IR lacks.

## Results
- **Historical Group 1, budget100:** E (D+hybrid) vs D: hidden genuine ≥80 12→18/75 (+6; 16→24%), structural family match 8→14/75, construction 38→44/100 (+6), accuracy 64.62→65.76%, but strict1000 **7/75→4/75 (−3)** and mechanism recovery 5→3, hallucination 26.25→28.04%; one timeout on `p24_hidden_counter_gate_v2_dev` (counter synthesis complexity). On missing36: structural ≥80 2→7/36, behavioral ≥80 2→8/36, strict1000 unchanged1/36. Specific: four coupled counters (v0,v2,v3,v4) and one two_indep v0 found genuine ≥80 with matching hybrid families; one queue_retry proxy (wrong family) passed 80-step but not strict.
- **Fresh sealed25, budget100:** E vs D: total hidden genuine ≥80 stays 6/60 but composition shifts: hybrid category 3→5, discrete 0→1, interacting 3→0; construction stays37/100 (math dynamic drives gain), complete1000 28→23, accuracy49.80→48.05%, hallucination29.48→36.52%, false-SAFE16,156→21,538, strict1000 6→1, timeouts13→14. Hybrid families therefore **do not improve fresh generalization and regress long-horizon fidelity**.
- **Compositional limits:** no queue+retry, arbitrary FSM, dynamic update ordering, feedback-loop discovery, or automatic subsystem validation; no continuous-discrete event mechanism discovery (e.g., the brief's resource+threshold+cooldown example was not demonstrated as a benchmark/experiment in Phase25). The observed 80-step gains are real but unvalidated/shallow; they demonstrate representational value of generic guarded/coupled counter schemas, not compositional reliability.
- **Recommendation:** Keep hybrid guarded/coupled counter schemas as *candidate/representation* tools behind strict independent validation; do not enable them by default until precision/long-horizon regression is fixed (E loses strict1000 and raises hallucinations fresh). Remove broad hybrid generation from production path; use only targeted families with reachability/counterexample validation in Phase 26.
