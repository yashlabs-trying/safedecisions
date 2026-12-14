#!/bin/bash
set -euo pipefail
source <(sed '$d' experimental/phase13/model.sh)
timeout 14000 python3 -u "experimental/phase15/$1.py" "${@:2}"
