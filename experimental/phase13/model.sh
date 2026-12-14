#!/bin/bash
set -euo pipefail
D=$(mktemp -d)
P=$PWD/reports/phase13/raw
sed -n '5p' scripts/phase12_model.sh | bash -e
tar xzf target/p12/runtime.tgz -C "$D"
dd if=target/p12/qwen.gguf of="$D/model" bs=4M status=none
echo "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e  $D/model" | sha256sum -c
export SD_PORT=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
"$D/llama-b13171/llama-server" -m "$D/model" --host 127.0.0.1 --port "$SD_PORT" -ngl 0 -t 4 -c 2048 -np 1 --no-webui >"$D/server" 2>&1 &
pid=$!
export SERVER_PID=$pid
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
for i in {1..180}; do
 kill -0 "$pid"
 if curl -fs "http://127.0.0.1:$SD_PORT/health" >/dev/null; then break; fi
 sleep 1
done
timeout 9000 python3 experimental/phase13/agent13.py "$@"
