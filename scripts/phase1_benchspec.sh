#!/usr/bin/env bash
set -uo pipefail
cd /mnt/c/Users/yashs/safedecisions
export PATH=$HOME/.cargo/bin:$PATH CARGO_TARGET_DIR=$HOME/sd-target
cargo build --release --quiet 2>&1 | tail -2
B=$HOME/sd-target/release/safedecisions
$B benchspec reports/phase1/raw/sqlite_specs/sqlite_insert_dept_0.json --action 'update_emp_salary(e0,200)' --steps 2000 --reps 5 > reports/phase1/raw/benchspec_sqlite.json
$B benchspec reports/phase1/raw/git_specs/git_commit_topic_0.json --action 'modify(topic_f1,1)' --steps 2000 --reps 5 > reports/phase1/raw/benchspec_git.json
$B benchspec examples/inference_scaling.json --action 'scale(api,3)' --steps 2000 --reps 5 > reports/phase1/raw/benchspec_example.json
cat reports/phase1/raw/benchspec_sqlite.json reports/phase1/raw/benchspec_git.json reports/phase1/raw/benchspec_example.json
