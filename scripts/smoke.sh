#!/usr/bin/env bash
set -uo pipefail
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$HOME/sd-target
cd /mnt/c/Users/yashs/safedecisions
B=$HOME/sd-target/release/safedecisions
echo "=== PLAN utilization<=0.5 ==="
$B plan examples/inference_scaling.json --goal 'utilization <= 0.5' --algo bfs --horizon 6 --budget 20000 | head -60
echo "=== VERIFY lookahead scale(api,1) h=3 ==="
$B verify examples/inference_scaling.json --action 'scale(api,1)' --horizon 3 --budget 20000 | head -80
echo "=== CHECKPLAN unsafe ==="
$B checkplan examples/inference_scaling.json --actions 'scale(api,1);set_load(api,9.0)' | head -60
echo "=== COMPARE ==="
$B compare examples/inference_scaling.json --actions 'scale(api,1);set_load(api,2.0);scale(api,4)' --horizon 2 --budget 20000 | head -80
echo "=== BRANCH ==="
$B branch examples/inference_scaling.json | head -60
