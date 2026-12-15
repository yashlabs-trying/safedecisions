# Phase 17-Q independent qualification reproduction

```bash
# worktree branch research/phase17-independent-qualification at c80d505 baseline
export PATH="$HOME/.cargo/bin:$PATH"
cargo test --release --locked
cargo build --release --locked --example phase17_driver

# Original Phase 17 claim reproduction (run from a disposable copy so implementation reports are not modified)
# copy phase17/, experimental/, reports/ then:
SD17_DRIVER=$PWD/target/release/examples/phase17_driver python3 experimental/phase17/run_qualification.py --tests A
SD17_DRIVER=$PWD/target/release/examples/phase17_driver python3 experimental/phase17/run_qualification.py --tests B,C,D,E,F,G,H,I,ablations

# Independent V2 sealed benchmark
python3 qualification/evaluate_v2.py full --budget 250 --timeout 20
python3 qualification/evaluate_v2.py modes
python3 qualification/evaluate_v2.py budgets
python3 qualification/long_horizon_v2.py
python3 qualification/extra_experiments.py adapter
python3 qualification/extra_experiments.py polarity
python3 qualification/extra_experiments.py false_safe
python3 qualification/extra_experiments.py memory
python3 qualification/extra_experiments.py composition
python3 qualification/economics_ablation.py economics
python3 qualification/economics_ablation.py ablation
```
