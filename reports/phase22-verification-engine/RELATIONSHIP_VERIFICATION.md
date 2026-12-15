# Relationship Verification

## Implementation

- `relationship` flag: `_dependency_pairs`, `_relationship_verification_pass`.
- Pairs chosen from rule dependencies: action A writes a variable read/written by action B (shared writes weighted lower), sorted by score; fallback all ordered pairs if model missing.
- Up to 3 sequences per pass, e.g., `[a,b,a,b,a,b]`, `[a,a,b,b,a,b]`, `[a,b]*4` (length6–8), executed from root; model compared open-loop; mismatches refit/rollback; dependency-directed, not whole environment retesting. Per-pass action cap min(28, remaining); performed once per model revision/adoption.

## Results

- Historical budget500 C/D/E/F: relationship actions 415/342/342/342; failures 1/0/0/0.
- Sealed: actions268/216/216/216; failures 2/0/0/0.
- Fresh: actions224/174/174/174; failures 2/0/0/0.
- Ablation BX (relationship-only) historical budget500: gen21/27, strict1000 15/27, construction26/36, accuracy83.3%, coverage89.3, hall6.70%, CPU **49.7 s** vs B fast-fit ~? (B main original fit 36s; BS20.6; BR15.4; BA15.4; BU16.8; BI13.6). BX has the highest CPU among ablations and no strict1000/accuracy improvement over BA/BR; modest accuracy/hall improvement relative to BS/BI but expensive.
- Relationship verification did not meaningfully improve interacting-hidden-variable discovery on fresh/sealed; interacting failures were largely latent-family/init/verification and budget/trigger issues. It may catch rare composition mismatches (1–2 in C) but most proxy/error detection came from rule/adaptive layers.

## Assessment

Layer3 is implemented and dependency-directed, but **does not produce a clear measurable benefit in these suites** and adds significant overhead; its reserved budget further reduces construction on fresh envs. It is useful as a diagnostic/safety check for known dependency graphs, not a primary driver of improvement. Future work should restrict it to high-suspicion changed/new mechanisms and low-cost pair selection rather than broad passes.
