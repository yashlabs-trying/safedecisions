# Reference and replay

Phase 9 starts at afd11d6f0e4a2bd6fb169c47f3392daf3abc1824. Phase 8A df1457f remains untouched. A no-hardlinks clone under target/phase9-reference produced the 1,523,344 byte reference with SHA-256 f654b104eb086a6fad179821cb61ef95e061eb93dd4138f59dcbc5348a078713. See baseline/host.txt for Windows-hosted Linux kernel, eight logical CPUs, i5-1155G7, 6.7 GiB available, tools and locked tree. Rust 1.100.1 release uses thin LTO, opt-level 3 and one codegen unit. Windows-native qualification remains untested under application control.

Baseline tests.txt records 51 passes. The baseline JSONL files record 205 historical rows, 45/50 engineering successes with four bounded misses and one unsupported, ten confirmation successes, 150 exhaustive comparisons, 180 real sequences and 75 ablation trials. assignment_fidelity.json records 10,000 historical checks. probes.json demonstrates the six additional counterexamples. Baseline scale.jsonl precedes native changes.

## Reproduction in a clean checkout

Use Linux Bash with Python 3.14, Git, GNU time, the locked Cargo cache, packaging and the distributions in raw/dependencies.json. Set FD_ROOT to the local pinned Downward release checkout. Keep the directory private. Use a new SERIES for new measurements. JSONL checkpoints are keyed by task within that directory. Never mix binaries in one series. Legacy controls rewrite their own summary files. To repeat the initial baseline run use the same replay sections from the reference clone with the reference executable. The initial replay used phase8b_retest.main with phase8b_audit.RAW redirected to the baseline directory. The commands below use the consolidated runner.

```bash
set -eo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export FD_ROOT=/mnt/c/Users/yashs/safedecisions/upstream/downward
mkdir -p target/p9
git clone --no-hardlinks --single-branch --branch phase8b/engineering-hardening . target/phase9-reference
for name in base rc; do
  root=.
  if [ "$name" = base ]; then root=target/phase9-reference; fi
  export CARGO_TARGET_DIR=$(mktemp -d)
  (cd "$root" && cargo test --locked --offline && cargo build --release --locked --offline)
  cp "$CARGO_TARGET_DIR/release/safedecisions" "target/p9/$name"
  target/p9/$name benchspec tasks/health_00.json --steps 2000 --reps 7
done
export SD_BIN=$PWD/target/p9/rc
export SERIES=repeat
python3 scripts/phase9.py inventory security isolation stress limits drift
python3 scripts/phase9.py controls engineering confirmation history fidelity comparison industry
python3 scripts/phase9.py soak pipeline fresh recovery solver
```

For paired scaling use SERIES=raw in an empty copy of the output directory, preserving sealed.json and confirmation.json, then run `python3 scripts/phase9.py profile`. The runner selects paired mode only for raw. Fidelity checkpoints every fixture and may be resumed if a 900-second session expires. All times include local host variability.
