#!/bin/bash
set -euo pipefail
P=reports/phase14/raw
mkdir -p "$P"
# Reuse the pinned loopback-only CPU launcher and its checksums.
source <(sed '$d' experimental/phase13/model.sh)
timeout 18000 python3 -u "experimental/phase14/$1.py" "${@:2}"
