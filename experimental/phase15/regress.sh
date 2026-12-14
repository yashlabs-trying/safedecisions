#!/bin/bash
set -euo pipefail
P=reports/phase15/raw
mkdir -p "$P"
# Read the Phase 14 scripts, redirect all generated evidence to this phase.
sed 's@reports/phase13/raw@reports/phase15/raw@g' experimental/phase13/baseline.sh | bash >"$P/core.txt" 2>&1
PYTHONPATH=experimental/phase13 python3 -m unittest checks >"$P/tests13.txt" 2>&1
PYTHONPATH=experimental/phase14 python3 -c "import verify;verify.dump=lambda *a:None;verify.main()" >"$P/tests14.txt"
