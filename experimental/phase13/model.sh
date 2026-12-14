#!/bin/bash
set -euo pipefail
D=$(mktemp -d)
P=$PWD/reports/phase13/raw
head -n 6 scripts/phase12_model.sh | tail -2 | bash -e
tar xzf target/p12/runtime.tgz -C "$D"
cp target/p12/qwen.gguf "$D/model"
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
