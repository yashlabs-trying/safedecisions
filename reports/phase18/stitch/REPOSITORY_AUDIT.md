# Stitch Repository Audit

- Upstream: https://github.com/mlb2251/stitch, commit `350804b7b35807c78bd21c313785ae5152ae2985` (2026-09-08), MIT license.
- Actual implementation: Rust `stitch_core` with lambda-calculus program representation, top-down abstraction search, compression objective, utility scoring, parameterized abstractions, rewrite/expansion, egraph/compression support; `compress` CLI accepts JSON list of Lisp-like programs and emits inventions/rewrites/compression.
- Build verified with Rust 1.100.1; native `simple1` and `cogsci/nuts-bolts` examples executed (37ms, 6.06× cost compression, 25.9MB peak RSS). Upstream abstractions found 5 inventions/1.647× on our learned rule corpus.
- No environment interface, observation learning, correctness validation, or SafeDecisions/Graph IR bridge. Stitch learns reusable syntactic abstractions only; frequency/compression are not correctness evidence.
- Integration can be offline (CLI/JSON) or minimal Rust library; it is Rust, which fits future native memory layer, but abstraction format differs from Graph IR/AST and requires mapping/validation.
