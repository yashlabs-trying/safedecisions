# Phase 17 reproduction

All commands are CPU-only and require no paid API or GPU. The native simulation core
was not modified; `examples/phase17_driver.rs` only wraps the existing library.

```bash
# 0. Build the unchanged core and the qualification example wrapper.
export PATH="$HOME/.cargo/bin:$PATH"
cargo test --release --locked
cargo build --release --locked --bin safedecisions --example phase17_driver

# 1. Baseline archive integrity reconciliation (preserves original manifest).
python3 - <<'PY'
from phase17.integrity import write_reconciled
print(write_reconciled()["mismatch_count"])
PY

# 2. Independent qualification tests (choose subsets or run all).
python3 experimental/phase17/run_qualification.py --tests A
python3 experimental/phase17/run_qualification.py --tests B,C,D,E,F,G,H,I,ablations

# 3. Export machine-readable evidence artifacts.
python3 experimental/phase17/export_artifacts.py

# 4. Generate reports from frozen raw results.
python3 experimental/phase17/write_reports.py
```

Raw results: `reports/phase17/raw/*.json`. Evidence artifacts:
`reports/phase17/evidence/*.json`.
