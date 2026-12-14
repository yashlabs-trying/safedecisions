#!/bin/bash
set -euo pipefail
P=reports/phase14/raw
mkdir -p "$P"
# Use fresh paths for every previous phase that writes results.
sed 's@reports/phase13/raw@reports/phase14/raw@g' experimental/phase13/baseline.sh | bash >"$P/core.txt" 2>&1
PYTHONPATH=experimental/phase13 python3 -c "import audit,sys; audit.dump=lambda *args: None;sys.argv.append('agents');audit.compare()" >"$P/archive_check.txt"
PYTHONPATH=experimental/phase13 python3 -m unittest checks >"$P/tests13.txt" 2>&1
sed 's@reports/phase13/raw/control@reports/phase14/raw/control@g' experimental/phase13/control.sh | bash
