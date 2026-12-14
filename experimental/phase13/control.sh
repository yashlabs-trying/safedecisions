#!/bin/bash
set -euo pipefail
# Interleaved placebo labels on the same binary. Run after inference exits.
sed 's@reports/phase12/raw/control@reports/phase13/raw/control@' scripts/phase12_control.sh | bash
