# cvc5 Verdict

**ADAPT SELECTED MECHANISMS / KEEP AS OPTIONAL OFFLINE RESEARCH TOOL.**

- Genuine measurable improvement: modular arithmetic synthesis 37.0%→97.75% held-out accuracy, 0/5→1/5 exact environments; bounded symbolic verification detects corrupted rules/composition efficiently (sat at all tested horizons) and proves simple invariants/inductive steps.
- No general solution: coupled counters 0/4, SQLite UNIQUE 0/5, permissions 1/5; grammar expansion mostly enlarges a manually predefined space; no entity lifting, Graph IR rendering, or learned-model fidelity proof.
- cvc5 should remain optional/offline for SyGuS/bounded verification; not a mandatory runtime dependency. Reimplement minimal modular/threshold/relational synthesis and bounded checks in our own Rust/Python where beneficial, or invoke cvc5 offline with pinned license/version.
- API V1 direct adoption: **NO GO**. Conditional/selected use: **CONDITIONAL GO**.
