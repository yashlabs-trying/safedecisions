#!/usr/bin/env bash
set -uo pipefail
cd /mnt/c/Users/yashs/safedecisions
B=$HOME/sd-target/release/safedecisions
echo "=== ldd (no Python / sqlite / network deps expected) ==="
ldd "$B" | head -10
echo "=== offline run: compile + simulate + verify with cleared env ==="
env -i PATH=/usr/bin:/bin HOME="$HOME" "$B" compile examples/inference_scaling.json
env -i PATH=/usr/bin:/bin HOME="$HOME" "$B" simulate examples/inference_scaling.json --actions 'scale(api,1)' --steps 1 > /tmp/off_sim.json
env -i PATH=/usr/bin:/bin HOME="$HOME" "$B" verify examples/inference_scaling.json --action 'scale(api,1)' --horizon 1 > /tmp/off_ver.json
cat /tmp/off_ver.json
echo "=== source/dependency metrics ==="
echo "src_lines=$(cat src/*.rs | wc -l)"
echo "test_lines=$(cat tests/*.rs | wc -l)"
echo "python_scripts_lines=$(cat scripts/*.py | wc -l)"
echo "binary_bytes=$(stat -c %s "$B")"
